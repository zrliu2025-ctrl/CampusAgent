from app.domain.schemas import UserProfile


def apply_feedback(profile: UserProfile, feedback: str) -> UserProfile:
    updated = profile.model_copy(deep=True)
    updated.participation_mode = "active"
    summary_items: list[str] = []
    for text in (updated.intent_summary, feedback):
        for item in text.splitlines():
            cleaned = item.strip()
            if cleaned and cleaned not in summary_items:
                summary_items.append(cleaned)
    updated.intent_summary = "\n".join(summary_items)
    return updated
