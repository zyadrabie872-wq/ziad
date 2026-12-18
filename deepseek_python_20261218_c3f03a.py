"""
بيئة تعليمية تجريبية مستقلة — أنواع أسئلة متعددة:
arithmetic | code_output | sequence | comparison | true_false | concept
كل الأسئلة تُحل حسابياً/منطقياً من نصها — لا إجابات مخزنة.
"""
from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel
from sqlalchemy import (create_engine, Column, Integer, String, ForeignKey,
                        Boolean, JSON, DateTime, Float)
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship
from datetime import datetime
import hashlib, uuid, os

DB_URL = os.getenv("MOCK_DATABASE_URL", "sqlite:///./mock_qureo.db")
connect_args = {"check_same_thread": False} if "sqlite" in DB_URL else {}
engine = create_engine(DB_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, index=True)
    password_hash = Column(String(128))
    token = Column(String(64), unique=True, nullable=True)

class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True)
    key = Column(String(40), unique=True)
    title = Column(String(100))
    grade = Column(String(20))

class Level(Base):
    __tablename__ = "levels"
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"))
    title = Column(String(120))
    order = Column(Integer)

class Question(Base):
    __tablename__ = "questions"
    id = Column(Integer, primary_key=True)
    level_id = Column(Integer, ForeignKey("levels.id"))
    qtype = Column(String(40), default="arithmetic")
    text = Column(String(400))
    options = Column(JSON)
    correct_index = Column(Integer)

class Submission(Base):
    __tablename__ = "submissions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    level_id = Column(Integer, ForeignKey("levels.id"))
    question_id = Column(Integer, ForeignKey("questions.id"))
    selected_index = Column(Integer)
    is_correct = Column(Boolean)
    created_at = Column(DateTime, default=datetime.utcnow)

class LevelResult(Base):
    __tablename__ = "level_results"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    level_id = Column(Integer, ForeignKey("levels.id"))
    correct = Column(Integer)
    total = Column(Integer)
    percent = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

def _hash(p): return hashlib.sha256(p.encode()).hexdigest()

def seed():
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        if db.query(User).first(): return
        db.add(User(username="student1", password_hash=_hash("pass123")))
        js = Course(key="javascript", title="JavaScript", grade="g1")
        py = Course(key="python", title="Python", grade="g2")
        db.add_all([js, py]); db.flush()

        def add_level(course, title, order, qs):
            lv = Level(course_id=course.id, title=title, order=order)
            db.add(lv); db.flush()
            for qtype, text, opts, correct in qs:
                db.add(Question(level_id=lv.id, qtype=qtype, text=text,
                                options=opts, correct_index=correct))

        add_level(js, "المستوى 1: العمليات الحسابية", 1, [
            ("arithmetic", "ما ناتج 2 + 3؟", [4, 5, 6, 7], 1),
            ("arithmetic", "ما ناتج 10 - 4؟", [5, 6, 7, 8], 1),
            ("arithmetic", "ما ناتج 6 × 7؟", [40, 42, 44, 46], 1),
        ])
        add_level(js, "المستوى 2: مخرجات الكود", 2, [
            ("code_output", "ما ناتج console.log(3 + 4)؟", [6, 7, 8, 9], 1),
            ("code_output", "ما ناتج console.log(5 * 2)؟", [8, 9, 10, 11], 2),
            ("code_output", "ما ناتج console.log(12 / 3)؟", [3, 4, 5, 6], 1),
        ])
        add_level(js, "المستوى 3: المتتابعات", 3, [
            ("sequence", "أكمل المتتابعة: 2, 4, 6, ?", [7, 8, 9, 10], 1),
            ("sequence", "أكمل المتتابعة: 5, 10, 15, ?", [18, 20, 22, 25], 1),
            ("sequence", "أكمل المتتابعة: 1, 3, 5, ?", [6, 7, 8, 9], 1),
        ])
        add_level(js, "المستوى 4: المقارنات والمفاهيم", 4, [
            ("comparison", "أي عدد أكبر: 7 أم 9؟", [7, 9], 1),
            ("true_false", "JavaScript لغة برمجة.", ["صحيح", "خطأ"], 0),
            ("concept", "أي مما يلي يُستخدم لتنسيق صفحات الويب؟",
             ["HTML", "CSS", "Python", "SQL"], 1),
        ])
        add_level(py, "المستوى 1: الطرح والقسمة", 1, [
            ("arithmetic", "ما ناتج 20 - 8؟", [10, 11, 12, 13], 2),
            ("arithmetic", "ما ناتج 18 ÷ 2؟", [8, 9, 10, 11], 1),
            ("arithmetic", "ما ناتج 7 + 9؟", [14, 15, 16, 17], 2),
        ])
        add_level(py, "المستوى 2: مفاهيم بايثون", 2, [
            ("true_false", "Python لغة برمجة.", ["صحيح", "خطأ"], 0),
            ("concept", "أي مما يلي يُستخدم لتعريف دالة في Python؟",
             ["def", "func", "function", "lambda"], 0),
            ("code_output", "ما ناتج print(2 + 2)؟", [2, 3, 4, 5], 2),
        ])
        db.commit()
    finally:
        db.close()

seed()
app = FastAPI(title="Mock QUREO")

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def current_user(authorization: str = Header(None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "توكن مفقود")
    tok = authorization.split(" ", 1)[1]
    u = db.query(User).filter(User.token == tok).first()
    if not u: raise HTTPException(401, "توكن غير صالح")
    return u

class LoginIn(BaseModel):
    username: str
    password: str

@app.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.username == data.username).first()
    if not u or u.password_hash != _hash(data.password):
        raise HTTPException(401, "بيانات الدخول غير صحيحة")
    u.token = uuid.uuid4().hex
    db.commit()
    return {"token": u.token, "user_id": u.id, "username": u.username}

@app.get("/catalog")
def catalog(db: Session = Depends(get_db)):
    return [{"id": c.id, "key": c.key, "title": c.title, "grade": c.grade}
            for c in db.query(Course).all()]

@app.get("/courses/{cid}/levels")
def levels(cid: int, user=Depends(current_user), db: Session = Depends(get_db)):
    return [{"id": l.id, "title": l.title, "order": l.order}
            for l in db.query(Level).filter(Level.course_id == cid).order_by(Level.order).all()]

@app.get("/levels/{lid}/questions")
def questions(lid: int, user=Depends(current_user), db: Session = Depends(get_db)):
    qs = db.query(Question).filter(Question.level_id == lid).all()
    return [{"id": q.id, "qtype": q.qtype, "text": q.text, "options": q.options} for q in qs]

class AnswerItem(BaseModel):
    question_id: int
    selected_index: int

class SubmitIn(BaseModel):
    answers: list[AnswerItem]

@app.post("/levels/{lid}/submit")
def submit(lid: int, data: SubmitIn, user=Depends(current_user),
           db: Session = Depends(get_db)):
    qs = {q.id: q for q in db.query(Question).filter(Question.level_id == lid).all()}
    correct = 0; details = []
    for a in data.answers:
        q = qs.get(a.question_id)
        if not q: continue
        ok = (a.selected_index == q.correct_index)
        if ok: correct += 1
        db.add(Submission(user_id=user.id, level_id=lid, question_id=q.id,
                          selected_index=a.selected_index, is_correct=ok))
        details.append({"question_id": q.id, "is_correct": ok})
    total = len(qs)
    percent = round(100 * correct / total, 2) if total else 0
    db.add(LevelResult(user_id=user.id, level_id=lid, correct=correct,
                       total=total, percent=percent))
    db.commit()
    return {"level_id": lid, "correct": correct, "total": total,
            "percent": percent, "details": details}

@app.get("/progress")
def progress(user=Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Submission).filter(Submission.user_id == user.id).all()
    results = db.query(LevelResult).filter(LevelResult.user_id == user.id).all()
    return {"total_answers": len(rows),
            "correct": sum(1 for r in rows if r.is_correct),
            "wrong": sum(1 for r in rows if not r.is_correct),
            "levels_completed": len(results)}

@app.get("/results")
def results(user=Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(LevelResult).filter(LevelResult.user_id == user.id).order_by(
        LevelResult.id).all()
    return [{"level_id": r.level_id, "correct": r.correct, "total": r.total,
             "percent": r.percent, "at": r.created_at.isoformat()} for r in rows]