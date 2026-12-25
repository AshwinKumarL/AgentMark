from riskbench.bridge.triggers import MessageQueue, decision_due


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
