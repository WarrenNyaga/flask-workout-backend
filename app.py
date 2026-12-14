from datetime import date
import os
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", "sqlite:///workout.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY", "dev-secret-change-in-prod")

db = SQLAlchemy(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)
CORS(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    workouts = db.relationship("Workout", backref="user", cascade="all, delete-orphan")


class Workout(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    date = db.Column(db.Date, default=date.today, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    exercises = db.relationship("ExerciseLog", backref="workout", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "date": self.date.isoformat(),
            "exercises": [e.to_dict() for e in self.exercises],
        }


class ExerciseLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sets = db.Column(db.Integer, nullable=False)
    reps = db.Column(db.Integer, nullable=False)
    weight = db.Column(db.Float, default=0.0)
    workout_id = db.Column(db.Integer, db.ForeignKey("workout.id"), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "sets": self.sets,
            "reps": self.reps,
            "weight": self.weight,
        }
@app.get("/")
def index():
    return jsonify({"message": "Workout Tracker API", "health": "/api/health"}), 200

@app.get("/api/health")
def health():
    return jsonify({"status": "ok"}), 200


@app.post("/api/auth/register")
def register():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""




    if not username or not email or not password:
        return jsonify({"error": "username, email, and password are required"}), 400
    if User.query.filter((User.username == username) | (User.email == email)).first():
        return jsonify({"error": "User already exists"}), 409

    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password),
    )
    db.session.add(user)
    db.session.commit()
    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": {"id": user.id, "username": user.username}}), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password"}), 401

    token = create_access_token(identity=str(user.id))
    return jsonify({"token": token, "user": {"id": user.id, "username": user.username}}), 200


@app.get("/api/workouts")
@jwt_required()
def get_workouts():
    user_id = int(get_jwt_identity())
    workouts = Workout.query.filter_by(user_id=user_id).order_by(Workout.date.desc()).all()
    return jsonify([w.to_dict() for w in workouts]), 200


@app.post("/api/workouts")
@jwt_required()
def create_workout():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 400

    workout_date = date.fromisoformat(data["date"]) if data.get("date") else date.today()
    workout = Workout(title=title, date=workout_date, user_id=user_id)

    for ex in data.get("exercises", []):
        workout.exercises.append(
            ExerciseLog(
                name=ex["name"],
                sets=int(ex["sets"]),
                reps=int(ex["reps"]),
                weight=float(ex.get("weight", 0)),
            )
        )

    db.session.add(workout)
    db.session.commit()
    return jsonify(workout.to_dict()), 201


@app.patch("/api/workouts/<int:workout_id>")
@jwt_required()
def update_workout(workout_id):
    user_id = int(get_jwt_identity())
    workout = Workout.query.filter_by(id=workout_id, user_id=user_id).first()
    if not workout:
        return jsonify({"error": "Workout not found"}), 404

    data = request.get_json() or {}
    if "title" in data:
        workout.title = data["title"].strip()
    if "date" in data:
        workout.date = date.fromisoformat(data["date"])

    db.session.commit()
    return jsonify(workout.to_dict()), 200


@app.delete("/api/workouts/<int:workout_id>")
@jwt_required()
def delete_workout(workout_id):
    user_id = int(get_jwt_identity())
    workout = Workout.query.filter_by(id=workout_id, user_id=user_id).first()
    if not workout:
        return jsonify({"error": "Workout not found"}), 404

    db.session.delete(workout)
    db.session.commit()
    return jsonify({"message": "Workout deleted"}), 200


if __name__ == "__main__":
    app.run(debug=True)