"""Unit tests for StickyRouter (Bonus B1)."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, low: int, high: int) -> str:
    i = 0
    while True:
        sid = f"sess-{i}"
        b = router.bucket(sid)
        if low <= b < high:
            return sid
        i += 1


def test_sticky_session_across_percent_changes():
    router = StickyRouter(salt="test-b1")
    s_canary = _find_session_in_range(router, 0, 5)
    s_mid = _find_session_in_range(router, 10, 25)

    router.set_percent(5)
    assert router.assign(s_canary) == "canary"
    assert router.assign(s_mid) == "stable"

    # Tăng tỉ lệ canary 5% -> 25% -> 50%: session đã gán "stable" vẫn phải giữ "stable"
    router.set_percent(25)
    assert router.assign(s_mid) == "stable"
    router.set_percent(50)
    assert router.assign(s_mid) == "stable"

    # Hạ tỉ lệ xuống 0%: session đã gán "canary" vẫn giữ "canary" cho tới khi đóng
    router.set_percent(0)
    assert router.assign(s_canary) == "canary"


def test_abort_routes_new_sessions_to_stable_and_returns_sorted_canary_list():
    router = StickyRouter(salt="test-b1")
    s1 = _find_session_in_range(router, 0, 25)
    s2 = _find_session_in_range(router, 0, 25)
    if s1 == s2:
        s2 = s1 + "-alt"
        while not (0 <= router.bucket(s2) < 25):
            s2 += "x"
    s_stable = _find_session_in_range(router, 50, 100)
    s_new = _find_session_in_range(router, 0, 5)

    router.set_percent(25)
    assert router.assign(s2) == "canary"
    assert router.assign(s1) == "canary"
    assert router.assign(s_stable) == "stable"

    drain_list = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert drain_list == sorted([s1, s2])

    # Session đang mở giữ nguyên cohort sau abort; session mới luôn vào "stable"
    assert router.assign(s1) == "canary"
    assert router.assign(s_stable) == "stable"
    assert router.assign(s_new) == "stable"

    # Ngay cả nếu tăng percent lại khi đã aborted, session mới vẫn đi "stable"
    router.set_percent(100)
    assert router.assign("brand-new-session") == "stable"


def test_end_session_releases_assignment():
    router = StickyRouter(salt="test-b1")
    s_mid = _find_session_in_range(router, 10, 25)

    router.set_percent(5)
    assert router.assign(s_mid) == "stable"

    router.end_session(s_mid)
    assert s_mid not in router.assignments

    router.set_percent(50)
    assert router.assign(s_mid) == "canary"
