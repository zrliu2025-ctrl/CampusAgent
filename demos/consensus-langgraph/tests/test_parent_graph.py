import inspect

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.domain.schemas import Evaluation, ParticipantInput, Proposal, UserProfile
from app.graph.parent import build_parent_graph, initial_parent_state


class ParentFakeSuite:
    def __init__(self):
        self.proposal_contexts = []

    def generate_profile(self, participant, topic):
        silent = participant.user_id == "c" and "不想" not in participant.input_text
        return UserProfile(
            user_id=participant.user_id,
            name=participant.name,
            participation_mode="silent_accept" if silent else "active",
            explicit_proposal=participant.input_text if participant.user_id == "a" else None,
        )

    def revise_profile(self, profile, feedback, topic):
        return profile.model_copy(
            update={
                "participation_mode": "active",
                "intent_summary": "\n".join(filter(None, [profile.intent_summary, feedback])),
                "public_preferences": [*profile.public_preferences, feedback],
            }
        )

    def generate_proposal(
        self, topic, profile, history, prior_results, concession_level, agent_round
    ):
        self.proposal_contexts.append(
            {
                "user_id": profile.user_id,
                "agent_round": agent_round,
                "history": history,
                "prior_results": prior_results,
            }
        )
        return Proposal(
            id=f"r{agent_round}-{profile.user_id}",
            author_user_id=profile.user_id,
            title=f"{profile.name}方案",
            cuisine="火锅" if profile.user_id != "c" else "简餐",
            start_time="19:00",
            budget="80 元以内",
            explanation=f"{profile.name}的公开测试理由",
            plan=f"{profile.name}方案",
            summary=f"{profile.name}方案",
            agent_round=agent_round,
        )

    def generate_proposal_stream(
        self, topic, profile, history, prior_results, concession_level, agent_round, emit
    ):
        proposal = self.generate_proposal(
            topic, profile, history, prior_results, concession_level, agent_round
        )
        emit(proposal.spoken_text)
        return proposal

    def evaluate(self, topic, profile, proposals):
        return [
            Evaluation(
                agent_id=profile.user_id,
                proposal_id=proposal.id,
                decision="accept",
                satisfaction=80,
                public_reason="可以接受",
            )
            for proposal in proposals
        ]


class FailsFirstProfileRevisionSuite(ParentFakeSuite):
    def __init__(self):
        super().__init__()
        self.revision_attempts = {}

    def revise_profile(self, profile, feedback, topic):
        self.revision_attempts[profile.user_id] = self.revision_attempts.get(profile.user_id, 0) + 1
        if profile.user_id == "b" and self.revision_attempts[profile.user_id] == 1:
            raise ValueError("temporary profile parse error")
        return super().revise_profile(profile, feedback, topic)


def participants():
    return [
        ParticipantInput(user_id="a", name="小安", input_text="18:00 吃火锅"),
        ParticipantInput(user_id="b", name="小白", input_text="六点太早"),
        ParticipantInput(user_id="c", name="小陈", input_text="都可以"),
    ]


def test_human_rejection_starts_new_cycle_and_activates_silent_user(tmp_path):
    graph = build_parent_graph(
        ParentFakeSuite(),
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "session-1"}}

    first = graph.invoke(initial_parent_state("session-1", "今晚聚餐", participants(), 2, 3), config)
    confirmed = graph.invoke(
        Command(resume={"profiles": [profile.model_dump() for profile in first["profiles"].values()]}),
        config,
    )
    assert confirmed["human_cycle"] == 1
    assert "__interrupt__" in confirmed

    second = graph.invoke(
        Command(
            resume={
                "decisions": [
                    {"user_id": "a", "decision": "accept"},
                    {"user_id": "b", "decision": "accept"},
                    {"user_id": "c", "decision": "reject", "feedback": "其实我不想吃火锅"},
                ]
            }
        ),
        config,
    )
    state = graph.get_state(config).values

    assert state["human_cycle"] == 2
    assert state["status"] == "awaiting_revised_profiles"
    assert state["profiles"]["c"].participation_mode == "active"
    assert "其实我不想吃火锅" in state["profiles"]["c"].intent_summary
    assert state["current_result"] is None
    assert "__interrupt__" in second

    resumed = graph.invoke(
        Command(resume={"profiles": [profile.model_dump() for profile in state["profiles"].values()]}),
        config,
    )
    assert resumed["current_result"].agent_round == 1
    assert "__interrupt__" in resumed


def test_profile_revision_retries_only_failed_user_and_reports_progress(tmp_path):
    suite = FailsFirstProfileRevisionSuite()
    graph = build_parent_graph(suite, checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "session-revision-retry"}}
    first = graph.invoke(
        initial_parent_state("session-revision-retry", "今晚聚餐", participants(), 1, 3),
        config,
    )
    graph.invoke(
        Command(resume={"profiles": [profile.model_dump() for profile in first["profiles"].values()]}),
        config,
    )

    streamed = list(
        graph.stream(
            Command(
                resume={
                    "decisions": [
                        {"user_id": "a", "decision": "accept"},
                        {"user_id": "b", "decision": "reject", "feedback": "七点以后再开始"},
                        {"user_id": "c", "decision": "reject", "feedback": "不想吃火锅"},
                    ]
                }
            ),
            config,
            stream_mode=["custom", "values"],
        )
    )
    custom = [payload for mode, payload in streamed if mode == "custom"]
    completed = [item for item in custom if item["type"] == "profile_revision_completed"]

    assert suite.revision_attempts == {"b": 2, "c": 1}
    assert {item["profile"]["user_id"] for item in completed} == {"b", "c"}
    assert sorted((item["completed"], item["total"]) for item in completed) == [(1, 2), (2, 2)]
    assert graph.get_state(config).values["status"] == "awaiting_revised_profiles"


def test_third_human_rejection_stops_without_fourth_cycle(tmp_path):
    suite = ParentFakeSuite()
    graph = build_parent_graph(
        suite,
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "session-limit"}}
    first = graph.invoke(initial_parent_state("session-limit", "今晚聚餐", participants(), 1, 3), config)
    graph.invoke(
        Command(resume={"profiles": [profile.model_dump() for profile in first["profiles"].values()]}),
        config,
    )
    rejection = Command(
        resume={
            "decisions": [
                {"user_id": "a", "decision": "reject", "feedback": "私密拒绝原因-还不满意"},
                {"user_id": "b", "decision": "accept"},
                {"user_id": "c", "decision": "accept"},
            ]
        }
    )

    graph.invoke(rejection, config)
    state = graph.get_state(config).values
    graph.invoke(Command(resume={"profiles": [item.model_dump() for item in state["profiles"].values()]}), config)
    graph.invoke(rejection, config)
    state = graph.get_state(config).values
    graph.invoke(Command(resume={"profiles": [item.model_dump() for item in state["profiles"].values()]}), config)
    final = graph.invoke(rejection, config)

    assert "__interrupt__" not in final
    assert final["human_cycle"] == 3
    assert final["final_result"].status == "human_limit_reached"
    assert len(final["negotiation_runs"]) == 3

    prior_lengths = [len(item["prior_results"]) for item in suite.proposal_contexts]
    assert prior_lengths == [0, 0, 1, 1, 2, 2]
    second_cycle_prior = suite.proposal_contexts[2]["prior_results"][0].model_dump()
    assert set(second_cycle_prior) == {
        "human_cycle",
        "agent_round",
        "source",
        "best_proposal",
        "best_proposer_user_id",
        "human_decision_counts",
        "scoreboard",
        "public_evaluation_summary",
    }
    assert second_cycle_prior["human_cycle"] == 1
    assert second_cycle_prior["best_proposal"]["author_user_id"] in {"a", "b"}
    assert second_cycle_prior["human_decision_counts"] == {"accept": 2, "reject": 1, "timeout": 0}
    assert second_cycle_prior["scoreboard"]["average_satisfaction"] == 80
    assert second_cycle_prior["scoreboard"]["minimum_satisfaction"] == 80
    assert second_cycle_prior["public_evaluation_summary"] == ["可以接受"]
    serialized = __import__("json").dumps(
        [item.model_dump() for item in suite.proposal_contexts[-1]["prior_results"]],
        ensure_ascii=False,
    )
    assert "私密拒绝原因-还不满意" not in serialized
    assert "feedback" not in serialized
    assert "profiles" not in serialized
    assert "memory_text" not in serialized


def test_parent_stream_forwards_child_events_with_human_cycle(tmp_path):
    graph = build_parent_graph(
        ParentFakeSuite(),
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "session-stream"}}
    first = graph.invoke(initial_parent_state("session-stream", "今晚聚餐", participants(), 1, 3), config)

    streamed = list(
        graph.stream(
            Command(resume={"profiles": [profile.model_dump() for profile in first["profiles"].values()]}),
            config,
            stream_mode=["custom", "values"],
        )
    )
    custom = [payload for mode, payload in streamed if mode == "custom"]

    assert any(item["type"] == "proposal_delta" for item in custom)
    assert all(item["human_cycle"] == 1 for item in custom)
    assert custom[-1]["type"] == "human_confirmation_required"
    state = graph.get_state(config).values
    assert state["negotiation_runs"][0].human_cycle == 1


def test_parent_graph_has_no_long_term_memory_dependency_or_state_field():
    assert list(inspect.signature(build_parent_graph).parameters) == ["suite", "checkpointer"]

    state = initial_parent_state("session", "今晚聚餐", participants(), 3, 3)

    assert "memories" not in state


def test_initial_parent_state_keeps_dorm_scenario():
    state = initial_parent_state(
        "dorm-session",
        "制定宿舍公约",
        participants(),
        3,
        3,
        scenario="dorm",
    )

    assert state["scenario"] == "dorm"
