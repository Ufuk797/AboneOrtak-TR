from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # İlişkiler
    owned_groups = db.relationship("Group", backref="owner", lazy=True)
    memberships = db.relationship("Membership", backref="user", lazy=True)
    payments = db.relationship("Payment", backref="user", lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {"id": self.id, "email": self.email}


class Group(db.Model):
    """
    Örnek:
    - service_name: 'Netflix', 'Spotify', 'YouTube Premium'
    - total_slots: toplam kişi sayısı (ör: 4)
    - price_total: toplam aylık fiyat (ör: 200.0)
    """

    id = db.Column(db.Integer, primary_key=True)

    service_name = db.Column(db.String(80), nullable=False)
    title = db.Column(db.String(120), nullable=False)  # kullanıcıya görünen isim
    description = db.Column(db.String(255))

    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    total_slots = db.Column(db.Integer, nullable=False, default=4)
    price_total = db.Column(db.Float, nullable=False)

    is_active = db.Column(db.Boolean, default=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    memberships = db.relationship("Membership", backref="group", lazy=True)
    payments = db.relationship("Payment", backref="group", lazy=True)

    @property
    def used_slots(self) -> int:
        return sum(1 for m in self.memberships if m.status == "active")

    @property
    def free_slots(self) -> int:
        return max(self.total_slots - self.used_slots, 0)

    @property
    def price_per_slot(self) -> float:
        if self.total_slots <= 0:
            return self.price_total
        return round(self.price_total / self.total_slots, 2)

    def to_dict(self, include_members=False):
        data = {
            "id": self.id,
            "service_name": self.service_name,
            "title": self.title,
            "description": self.description,
            "owner_id": self.owner_id,
            "total_slots": self.total_slots,
            "used_slots": self.used_slots,
            "free_slots": self.free_slots,
            "price_total": self.price_total,
            "price_per_slot": self.price_per_slot,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_members:
            data["members"] = [m.to_dict() for m in self.memberships]
        return data


class Membership(db.Model):
    """
    Bir kullanıcının bir gruptaki üyeliği.
    role: 'owner' veya 'member'
    status: 'active', 'pending', 'left' vs.
    """

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)

    role = db.Column(db.String(20), default="member")  # 'owner' / 'member'
    status = db.Column(db.String(20), default="active")  # şimdilik 'active' kalsın

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_email": self.user.email if self.user else None,
            "group_id": self.group_id,
            "role": self.role,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }



class Payment(db.Model):
    """
    Ödeme kaydı.
    Şimdilik biz otomatik 'paid' yapacağız.
    Sonra PayTR / iyzico webhook burayı güncelleyecek.
    """

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)

    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), default="TRY")

    status = db.Column(db.String(20), default="pending")
    # 'pending', 'paid', 'failed' gibi durumlar için kullanacağız

    provider = db.Column(db.String(50), default="internal")  # 'paytr', 'iyzico' vs.
    provider_ref = db.Column(db.String(120))  # gateway tarafındaki id
    raw_response = db.Column(db.Text)  # webhook/response loglamak için

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "group_id": self.group_id,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status,
            "provider": self.provider,
            "provider_ref": self.provider_ref,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
