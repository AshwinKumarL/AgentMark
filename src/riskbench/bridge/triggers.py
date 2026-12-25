from collections import deque


class MessageQueue:
    def __init__(self, limit):
        self.limit = limit
        self.messages = deque(maxlen=limit)
        self.events = []

    def publish(self, agent_id, message, time_s):
        text = " ".join(str(message).split())
        words = text.split()
        truncated = len(words) > 20
        text = " ".join(words[:20])
        if text:
            record = {
                "type": "message",
                "t": time_s,
                "agent": agent_id,
                "message": text,
                "truncated": truncated,
            }
            self.messages.append(record)
            self.events.append(record)
        return text


def decision_due(time_s, interval_s, last_decision_s=None, triggered=False):
    if triggered or last_decision_s is None:
        return True
    return time_s - last_decision_s >= interval_s


def triggered_for_agent(agent_id, events, seen_before=(), visible_now=()):
    if any(
        event.get("agent") == agent_id and event.get("type") in {"hit", "respawn"}
        for event in events
    ):
        return True
    return bool(set(visible_now) - set(seen_before))
