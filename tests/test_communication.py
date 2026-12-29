import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from philbert.communication import CommunicationSystem


def test_communication_notify():
    messages = []
    cs = CommunicationSystem()
    cs.set_callback(lambda m: messages.append(m))
    cs.notify("test message")
    assert messages == ["test message"]
    assert cs.pop_notifications() == ["test message"]
