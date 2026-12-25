from riskbench.bridge.triggers import MessageQueue, decision_due, triggered_for_agent


def test_decision_schedule_and_triggers():
    last = None
    due = []
    for t in range(11):
        if decision_due(t, 5, last):
            due.append(t)
            last = t
    assert due == [0, 5, 10]
    assert decision_due(3, 5, 0, triggered=True)


def test_messages_truncate_and_log():
    q = MessageQueue(10)
    text = q.publish("A1", " ".join(f"w{i}" for i in range(25)), 4)
    assert len(text.split()) == 20
    assert q.events[0]["truncated"] is True


def test_hit_respawn_and_first_seen_all_trigger_decisions():
    assert triggered_for_agent("A1", [{"type": "hit", "agent": "A1"}])
    assert triggered_for_agent("A1", [{"type": "respawn", "agent": "A1"}])
    assert triggered_for_agent("A1", [], {"B1"}, {"B1", "B2"})
    assert not triggered_for_agent("A1", [], {"B1"}, {"B1"})
