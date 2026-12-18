@app.post("/api/simulation/run")
def run_simulation(payload: dict,
                   user: models.User = Depends(auth.get_current_user),
                   db: Session = Depends(get_db)):
    if not user.attempts_unlimited and user.attempts_remaining <= 0:
        raise HTTPException(402, "لقد انتهت محاولاتك المتاحة.")
    if not user.attempts_unlimited:
        user.attempts_remaining -= 1
    try:
        engine = SimulationEngine(settings.SIMULATION_BASE_URL,
                                  payload.get("username", "student1"),
                                  payload.get("password", "pass123"))
        result = engine.run_full_simulation(payload.get("course"))
    except SimulationError as e:
        db.add(models.AttemptLog(user_id=user.id, action="simulation",
                                 result="failed", detail=str(e)))
        db.commit()
        raise HTTPException(400, str(e))

    job_id = str(uuid.uuid4())
    db.add(models.Job(id=job_id, user_id=user.id, status="done", progress=100,
                      total=result["total_answers"], mode="simulation",
                      result_json=json.dumps(result, ensure_ascii=False),
                      finished_at=datetime.utcnow()))
    db.add(models.SimulationRun(
        user_id=user.id, username=result["username"],
        levels_processed=result["levels_processed"],
        total_answers=result["total_answers"], correct=result["correct"],
        wrong=result["wrong"], percent=result["percent"],
        elapsed_seconds=result["elapsed_seconds"],
        details_json=json.dumps(result["level_details"], ensure_ascii=False)))
    db.add(models.AttemptLog(user_id=user.id, action="simulation", result="success",
                             levels_processed=result["levels_processed"],
                             detail=json.dumps(result, ensure_ascii=False)))
    db.commit()
    return {"job_id": job_id, "mode": "simulation", "result": result}

@app.get("/api/simulation/history")
def simulation_history(user: models.User = Depends(auth.get_current_user),
                       db: Session = Depends(get_db)):
    rows = db.query(models.SimulationRun).filter_by(user_id=user.id).order_by(
        models.SimulationRun.id.desc()).limit(20).all()
    return [{"id": r.id, "username": r.username, "levels": r.levels_processed,
             "correct": r.correct, "wrong": r.wrong, "percent": r.percent,
             "elapsed": r.elapsed_seconds, "at": r.created_at.isoformat()}
            for r in rows]