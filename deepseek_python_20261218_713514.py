import subprocess, time, sys, os, pytest, httpx

MOCK_PORT = 9001
BASE = f"http://127.0.0.1:{MOCK_PORT}"

@pytest.fixture(scope="module")
def mock_server():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "mock_qureo.server:app",
         "--port", str(MOCK_PORT), "--log-level", "warning"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    for _ in range(40):
        try:
            if httpx.get(f"{BASE}/catalog", timeout=1).status_code == 200:
                break
        except Exception: pass
        time.sleep(0.3)
    else:
        proc.terminate(); raise RuntimeError("لم تبدأ البيئة التجريبية")
    yield
    proc.terminate(); proc.wait(timeout=5)

def test_1_login_and_wrong_password(mock_server):
    from app.engine.simulation import SimulationEngine, SimulationError
    e = SimulationEngine(BASE, "student1", "pass123"); d = e.login()
    assert d["username"] == "student1" and d["token"]
    with pytest.raises(SimulationError):
        SimulationEngine(BASE, "student1", "wrong").login()

def test_2_full_simulation_all_question_types(mock_server):
    from app.engine.simulation import SimulationEngine
    e = SimulationEngine(BASE, "student1", "pass123")
    r = e.run_full_simulation()
    # 5 مستويات JavaScript + 2 مستوى Python = 7 مستويات
    assert r["levels_processed"] == 7
    assert r["total_answers"] == 21          # 7 × 3
    assert r["correct"] == 21                # المحرك حل الأنواع الستة
    assert r["wrong"] == 0
    assert r["percent"] == 100.0
    assert r["elapsed_seconds"] > 0
    assert all(lv["correct"] == 3 for lv in r["level_details"])

def test_3_results_persisted_in_mock_db(mock_server):
    """يتحقق أن النتائج محفوظة فعلاً في قاعدة البيئة التجريبية."""
    e = SimulationEngine(BASE, "student1", "pass123"); e.login()
    r = e.client.get(f"{BASE}/results"); r.raise_for_status()
    assert len(r.json()) >= 7   # 7 LevelResult على الأقل من الاختبار السابق

def test_4_via_app_api_and_persistence(mock_server):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    c.post("/api/auth/register", json={"username": "e2euser", "password": "123456"})
    tok = c.post("/api/auth/login",
                 json={"username": "e2euser", "password": "123456"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    r = c.post("/api/simulation/run",
               json={"username": "student1", "password": "pass123"}, headers=h)
    assert r.status_code == 200
    res = r.json()["result"]
    assert res["mode"] == "simulation" and res["correct"] == 21
    # محاولة خُصمت
    assert c.get("/api/me", headers=h).json()["attempts_remaining"] == 4
    # النتيجة محفوظة في SimulationRun
    hist = c.get("/api/simulation/history", headers=h).json()
    assert len(hist) == 1 and hist[0]["correct"] == 21

def test_5_admin_cannot_be_accessed_by_user(mock_server):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    tok = c.post("/api/auth/login",
                 json={"username": "e2euser", "password": "123456"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/api/admin/users", headers=h).status_code == 403
    assert c.patch("/api/admin/users/1", json={"attempts_remaining": 999},
                   headers=h).status_code == 403