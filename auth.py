from flask import Blueprint, request
from models import db, User
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity,
)

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.post("/register")
def register():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password")

    if not email or not password:
        return {"error": "email ve password zorunlu"}, 400

    if User.query.filter_by(email=email).first():
        return {"error": "bu email zaten kayıtlı"}, 409

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return user.to_dict(), 201


@bp.post("/login")
def login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return {"error": "geçersiz kimlik bilgileri"}, 401

    # DİKKAT: identity string oldu
    token = create_access_token(identity=str(user.id))
    return {"access_token": token, "user": user.to_dict()}, 200


@bp.get("/me")
@jwt_required()
def me():
    # DİKKAT: identity'yi int'e çeviriyoruz
    uid = int(get_jwt_identity())
    user = User.query.get(uid)
    if not user:
        return {"error": "kullanıcı bulunamadı"}, 404
    return user.to_dict(), 200
