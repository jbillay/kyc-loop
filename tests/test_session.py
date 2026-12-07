from session import Session

def test_each_session_has_its_own_run_id():
    a = Session()
    b = Session()
    assert a.run_id != b.run_id