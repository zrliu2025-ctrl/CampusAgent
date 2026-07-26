import inspect
import time

from app.domain.schemas import Evaluation, Proposal, ProposalScore, PublicPriorResult, RoundRecord, UserProfile
from app.graph.negotiation import build_negotiation_graph, initial_negotiation_state


class FakeSuite:
    def __init__(self, always_reject=False):
        self.always_reject = always_reject
        self.proposal_users = []
        self.evaluation_users = []
        self.proposal_contexts = []

    def generate_proposal(
        self, topic, profile, history, prior_results, concession_level, agent_round
    ):
        self.proposal_users.append((agent_round, profile.user_id))
        self.proposal_contexts.append(
            {
                "agent_round": agent_round,
                "user_id": profile.user_id,
                "history": history,
                "history_id": id(history),
                "history_record_ids": [id(item) for item in history],
                "prior_results": prior_results,
                "concession_level": concession_level,
                "available_tolerances": profile.available_tolerances(agent_round),
            }
        )
        return Proposal(
            id=f"r{agent_round}-{profile.user_id}",
            author_user_id=profile.user_id,
            title=f"{profile.name}的方案",
            cuisine="火锅" if profile.user_id == "a" else "简餐",
            start_time="18:00" if profile.user_id == "a" else "19:00",
            budget="80 元以内",
            explanation=f"{profile.name}的公开测试理由",
            plan=f"我建议采用{profile.name}的第{agent_round}轮方案",
            summary=f"我建议采用{profile.name}的第{agent_round}轮方案",
            agent_round=agent_round,
        )

    def generate_proposal_stream(
        self, topic, profile, history, prior_results, concession_level, agent_round, emit
    ):
        emit("我建议")
        emit(f"采用{profile.name}的方案")
        return self.generate_proposal(
            topic, profile, history, prior_results, concession_level, agent_round
        )

    def evaluate(self, topic, profile, proposals):
        self.evaluation_users.append(profile.user_id)
        results = []
        for proposal in proposals:
            reject = self.always_reject and proposal.author_user_id != profile.user_id
            results.append(
                Evaluation(
                    agent_id=profile.user_id,
                    proposal_id=proposal.id,
                    decision="reject" if reject else "accept",
                    satisfaction=35 if reject else 80,
                    public_reason="时间不合适" if reject else "可以接受",
                )
            )
        return results


class FailsFirstProposalSuite(FakeSuite):
    def __init__(self):
        super().__init__()
        self.attempts = {}

    def generate_proposal_stream(
        self, topic, profile, history, prior_results, concession_level, agent_round, emit
    ):
        key = (agent_round, profile.user_id)
        self.attempts[key] = self.attempts.get(key, 0) + 1
        if profile.user_id == "a" and self.attempts[key] == 1:
            emit("半段无效发言")
            raise ValueError("结构错误")
        return super().generate_proposal_stream(
            topic, profile, history, prior_results, concession_level, agent_round, emit
        )


class FailsFirstEvaluationSuite(FakeSuite):
    def __init__(self):
        super().__init__()
        self.evaluation_attempts = {}

    def evaluate(self, topic, profile, proposals):
        self.evaluation_attempts[profile.user_id] = self.evaluation_attempts.get(profile.user_id, 0) + 1
        if profile.user_id == "a" and self.evaluation_attempts[profile.user_id] == 1:
            raise ValueError("temporary structured output error")
        return super().evaluate(topic, profile, proposals)


class UnevenSpeedProposalSuite(FakeSuite):
    def generate_proposal_stream(
        self, topic, profile, history, prior_results, concession_level, agent_round, emit
    ):
        if profile.user_id == "b":
            time.sleep(0.05)
        return super().generate_proposal_stream(
            topic, profile, history, prior_results, concession_level, agent_round, emit
        )


class MutatesReceivedContextSuite(FakeSuite):
    def generate_proposal(
        self, topic, profile, history, prior_results, concession_level, agent_round
    ):
        history[0].proposals[0].title = f"worker-{profile.user_id}-mutated-proposal"
        history[0].evaluations[0].public_reason = f"worker-{profile.user_id}-mutated-evaluation"
        prior_results[0].best_proposal.title = f"worker-{profile.user_id}-mutated-prior"
        return super().generate_proposal(
            topic, profile, history, prior_results, concession_level, agent_round
        )


def profiles():
    return {
        "a": UserProfile(
            user_id="a",
            name="小安",
            participation_mode="active",
            tolerable_constraints=["时间可延后", "可以改吃简餐"],
        ),
        "b": UserProfile(user_id="b", name="小白", participation_mode="active"),
        "c": UserProfile(user_id="c", name="小陈", participation_mode="silent_accept"),
    }


def test_only_active_agents_generate_and_evaluate():
    suite = FakeSuite()
    graph = build_negotiation_graph(suite)

    result = graph.invoke(initial_negotiation_state("今晚聚餐", profiles(), 3))

    assert {user_id for _, user_id in suite.proposal_users} == {"a", "b"}
    assert set(suite.evaluation_users) == {"a", "b"}
    assert result["best_result"].source == "agent_consensus"
    assert result["agent_round"] == 1


def test_agent_round_limit_returns_local_historical_best():
    suite = FakeSuite(always_reject=True)
    graph = build_negotiation_graph(suite)

    result = graph.invoke(initial_negotiation_state("今晚聚餐", profiles(), 2))

    assert result["agent_round"] == 2
    assert len(result["history"]) == 2
    assert result["best_result"].source == "agent_history_best"


def test_third_round_receives_all_completed_history_as_isolated_copies_and_releases_tolerances():
    suite = FakeSuite(always_reject=True)
    graph = build_negotiation_graph(suite)

    graph.invoke(initial_negotiation_state("今晚聚餐", profiles(), 3))

    contexts_by_round = {
        agent_round: [item for item in suite.proposal_contexts if item["agent_round"] == agent_round]
        for agent_round in (1, 2, 3)
    }
    assert all(item["history"] == [] for item in contexts_by_round[1])
    assert all([record.agent_round for record in item["history"]] == [1] for item in contexts_by_round[2])
    assert all([record.agent_round for record in item["history"]] == [1, 2] for item in contexts_by_round[3])
    for context in contexts_by_round[3]:
        for record in context["history"]:
            assert len(record.proposals) == 2
            assert len(record.evaluations) == 4
            assert len(record.scoreboard) == 2

    third_a, third_b = contexts_by_round[3]
    assert third_a["history_id"] != third_b["history_id"]
    assert set(third_a["history_record_ids"]).isdisjoint(third_b["history_record_ids"])

    a_contexts = [item for item in suite.proposal_contexts if item["user_id"] == "a"]
    assert [item["available_tolerances"] for item in a_contexts] == [
        [],
        ["时间可延后"],
        ["时间可延后", "可以改吃简餐"],
    ]
    assert [item["concession_level"] for item in a_contexts] == [0, 1, 2]


def test_proposal_workers_can_mutate_nested_context_without_changing_source_state():
    proposal = Proposal(
        id="source-proposal",
        author_user_id="a",
        title="source proposal title",
        explanation="source explanation",
        plan="19:00吃火锅，人均预算80元。",
        summary="19:00吃火锅，人均预算80元。",
    )
    evaluation = Evaluation(
        agent_id="b",
        proposal_id=proposal.id,
        decision="accept",
        satisfaction=80,
        public_reason="source evaluation reason",
    )
    source_round = RoundRecord(
        agent_round=1,
        proposals=[proposal],
        evaluations=[evaluation],
        scoreboard=[
            ProposalScore(
                proposal=proposal,
                agree_count=1,
                acceptable_count=1,
                reject_count=0,
                average_satisfaction=80,
                minimum_satisfaction=80,
                is_consensus=True,
            )
        ],
    )
    source_prior = PublicPriorResult(
        human_cycle=1,
        agent_round=1,
        source="agent_consensus",
        best_proposal=proposal,
        best_proposer_user_id="a",
    )
    source_state = initial_negotiation_state(
        "今晚聚餐", profiles(), 2, prior_results=[source_prior]
    )
    source_state["agent_round"] = 1
    source_state["history"] = [source_round]
    suite = MutatesReceivedContextSuite()

    result = build_negotiation_graph(suite).invoke(source_state)

    assert all("mutated" in item["history"][0].proposals[0].title for item in suite.proposal_contexts)
    assert source_round.proposals[0].title == "source proposal title"
    assert source_round.evaluations[0].public_reason == "source evaluation reason"
    assert source_prior.best_proposal.title == "source proposal title"
    assert result["history"][0].proposals[0].title == "source proposal title"
    assert result["prior_results"][0].best_proposal.title == "source proposal title"


def test_custom_stream_archives_round_only_after_complete_matrix():
    suite = FakeSuite()
    graph = build_negotiation_graph(suite)

    streamed = list(
        graph.stream(
            initial_negotiation_state("今晚聚餐", profiles(), 1),
            stream_mode=["custom", "values"],
        )
    )
    custom = [payload for mode, payload in streamed if mode == "custom"]

    assert any(item["type"] == "proposal_delta" for item in custom)
    completed = next(item for item in custom if item["type"] == "round_completed")
    assert len(completed["round"]["proposals"]) == 2
    assert len(completed["round"]["evaluations"]) == 4


def test_single_agent_stream_failure_retries_once_without_restarting_peers():
    suite = FailsFirstProposalSuite()
    graph = build_negotiation_graph(suite)

    streamed = list(
        graph.stream(
            initial_negotiation_state("今晚聚餐", profiles(), 1),
            stream_mode=["custom", "values"],
        )
    )
    custom = [payload for mode, payload in streamed if mode == "custom"]

    assert not any(item["type"] == "agent_retrying" for item in custom)
    deltas = [item for item in custom if item["type"] == "proposal_delta"]
    assert "半段无效发言" not in "".join(item["delta"] for item in deltas)
    assert suite.attempts[(1, "a")] == 2
    assert suite.attempts[(1, "b")] == 1


def test_single_evaluation_failure_retries_only_that_agent():
    suite = FailsFirstEvaluationSuite()

    result = build_negotiation_graph(suite).invoke(
        initial_negotiation_state("今晚聚餐", profiles(), 1)
    )

    assert result["best_result"].source == "agent_consensus"
    assert suite.evaluation_attempts == {"a": 2, "b": 1}


def test_proposal_characters_are_interleaved_for_parallel_roundtable_playback():
    graph = build_negotiation_graph(UnevenSpeedProposalSuite())

    streamed = list(
        graph.stream(
            initial_negotiation_state("今晚聚餐", profiles(), 1),
            stream_mode=["custom", "values"],
        )
    )
    custom = [payload for mode, payload in streamed if mode == "custom"]
    deltas = [item for item in custom if item["type"] == "proposal_delta"]
    completed_indexes = [
        index for index, item in enumerate(custom) if item["type"] == "proposal_completed"
    ]

    assert [item["user_id"] for item in deltas[:4]] == ["a", "b", "a", "b"]
    assert completed_indexes
    assert min(completed_indexes) > max(
        index for index, item in enumerate(custom) if item["type"] == "proposal_delta"
    )


def test_negotiation_state_and_initializer_have_no_memory_input():
    assert list(inspect.signature(initial_negotiation_state).parameters) == [
        "topic",
        "profiles",
        "max_agent_rounds",
        "prior_results",
        "scenario",
    ]

    state = initial_negotiation_state("今晚聚餐", profiles(), 3)

    assert "memories" not in state


def test_initial_negotiation_state_keeps_dorm_scenario():
    state = initial_negotiation_state(
        "制定宿舍公约",
        profiles(),
        3,
        scenario="dorm",
    )

    assert state["scenario"] == "dorm"
