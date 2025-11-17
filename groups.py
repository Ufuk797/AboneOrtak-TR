from flask import Blueprint, request as flask_request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import db, Group, Membership, User, Payment
import iyzipay
import random

bp = Blueprint("groups", __name__, url_prefix="/groups")


def current_user():
    """JWT'den kullanıcı nesnesini döndürür."""
    uid = int(get_jwt_identity())
    return User.query.get(uid)


@bp.post("")
@jwt_required()
def create_group():
    """
    Yeni grup oluşturur.
    (Bu fonksiyonda bir değişiklik yok)
    """
    data = flask_request.get_json(force=True)

    service_name = (data.get("service_name") or "").strip()
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    total_slots = data.get("total_slots") or 4
    price_total = data.get("price_total")

    if not service_name or not title or price_total is None:
        return {"error": "service_name, title ve price_total zorunlu"}, 400

    try:
        total_slots = int(total_slots)
        price_total = float(price_total)
    except ValueError:
        return {"error": "total_slots integer, price_total sayı olmalı"}, 400

    if total_slots <= 0 or price_total <= 0:
        return {"error": "total_slots ve price_total pozitif olmalı"}, 400

    user = current_user()
    if not user:
        return {"error": "kullanıcı bulunamadı"}, 404

    group = Group(
        service_name=service_name,
        title=title,
        description=description,
        owner_id=user.id,
        total_slots=total_slots,
        price_total=price_total,
    )

    db.session.add(group)
    db.session.flush()  # id almak için

    membership = Membership(
        user_id=user.id,
        group_id=group.id,
        role="owner",
        status="active",
    )

    db.session.add(membership)
    db.session.commit()

    return group.to_dict(include_members=True), 201


@bp.get("")
def list_groups():
    """
    Açık, aktif grupları listele.
    (Bu fonksiyonda bir değişiklik yok)
    """
    service_filter = flask_request.args.get("service")
    q = Group.query.filter_by(is_active=True)

    if service_filter:
        q = q.filter(Group.service_name.ilike(f"%{service_filter}%"))

    groups = q.order_by(Group.created_at.desc()).all()
    return [g.to_dict(include_members=False) for g in groups], 200


@bp.get("/my")
@jwt_required()
def my_groups():
    """
    Kullanıcının dahil olduğu aktif gruplar.
    (Bu fonksiyonda bir değişiklik yok)
    """
    user = current_user()
    if not user:
        return {"error": "kullanıcı bulunamadı"}, 404

    memberships = Membership.query.filter_by(user_id=user.id, status="active").all()
    group_ids = {m.group_id for m in memberships}
    if not group_ids:
        return [], 200

    groups = Group.query.filter(Group.id.in_(group_ids)).all()
    return [g.to_dict(include_members=True) for g in groups], 200


@bp.post("/<int:group_id>/join")
@jwt_required()
def join_group(group_id):
    """
    Gruba katılma isteği:
    - 1. 'pending' payment oluşturur
    - 2. Iyzico'dan 'paymentPageUrl' alır
    - 3. Frontend'e bu URL'i döner
    """
    user = current_user()
    if not user:
        return {"error": "kullanıcı bulunamadı"}, 404

    group = Group.query.get(group_id)
    if not group or not group.is_active:
        return {"error": "grup bulunamadı veya pasif"}, 404

    # Zaten aktif üye mi?
    existing_member = Membership.query.filter_by(
        user_id=user.id,
        group_id=group.id,
        status="active",
    ).first()
    if existing_member:
        return {"error": "zaten bu gruptasın"}, 409

    # Grupta boş yer var mı?
    if group.free_slots <= 0:
        return {"error": "grupta boş slot yok"}, 400

    # Zaten pending payment var mı?
    existing_payment = Payment.query.filter_by(
        user_id=user.id,
        group_id=group.id,
        status="pending",
    ).first()

    if not existing_payment:
        # Yeni pending payment oluştur
        payment = Payment(
            user_id=user.id,
            group_id=group.id,
            amount=group.price_per_slot,
            currency="TRY",
            status="pending",
            provider="iyzico",  # Sağlayıcıyı 'iyzico' olarak işaretle
        )
        db.session.add(payment)
        db.session.commit()  # ID alması için commit et
    else:
        payment = existing_payment

    # --- IYZICO ENTEGRASYONU BAŞLANGIÇ ---

    # 1. Iyzico ayarlarını config'den al
    options = {
        'api_key': current_app.config.get('IYZICO_API_KEY'),
        'secret_key': current_app.config.get('IYZICO_SECRET_KEY'),
        'base_url': current_app.config.get('IYZICO_BASE_URL')
    }

    if not options['api_key'] or not options['secret_key']:
        return {"error": "Iyzico ayarları eksik. .env dosyasını kontrol edin."}, 500

    # 2. Alıcı (Buyer) bilgilerini hazırla
    buyer = {
        'id': str(user.id),
        'name': user.email.split('@')[0],  # Demo veri
        'surname': 'Kullanici',  # Demo veri
        'gsm_number': '+905330000000',  # Demo veri
        'email': user.email,
        'identity_number': '74300864791',  # Iyzico sandbox için geçerli test TC
        'registration_address': 'Nidakule Göztepe, Merdivenköy Mah. Bora Sok. No:1',
        'ip': flask_request.remote_addr or '127.0.0.1',
        'city': 'Istanbul',
        'country': 'Turkey'
    }

    # 3. Adres bilgileri (Iyzico için zorunlu)
    address = {
        'contact_name': user.email.split('@')[0] + ' Kullanici',
        'city': 'Istanbul',
        'country': 'Turkey',
        'address': 'Nidakule Göztepe, Merdivenköy Mah. Bora Sok. No:1',
        'zip_code': '34742'
    }

    # 4. Sepet (Basket) bilgisi
    basket_items = [
        {
            'id': f"G{group.id}",  # Ürün ID
            'name': group.title,
            'category1': 'Dijital Abonelik',
            'item_type': 'VIRTUAL',  # Fiziksel olmayan ürün
            'price': str(payment.amount)
        }
    ]

    # 5. Iyzico'ya gönderilecek ana istek
    iyzi_request = {
        'locale': 'tr',
        'conversation_id': f"pid-{payment.id}-{random.randint(1000, 9999)}",  # Benzersiz olmalı
        'price': str(payment.amount),
        'paid_price': str(payment.amount),
        'currency': 'TRY',
        'basket_id': str(payment.id),  # ÇOK ÖNEMLİ: Bizim Payment ID'miz.
        'payment_group': 'PRODUCT',

        # !! ÇOK ÖNEMLİ !!
        # Burası Iyzico'nun ödeme sonrası sinyal (webhook) göndereceği adres.
        # '127.0.0.1' OLAMAZ. Internet'e açık bir adres olmalı.
        # Test için 'ngrok' aracını kullanacağız.
        'callback_url': "https://YOUR_NGROK_DOMAIN_HERE/payments/callback",  # <--- BURAYI DAHA SONRA GÜNCELLEYECEĞİZ

        'enabled_installments': ['1'],
        'buyer': buyer,
        'shipping_address': address,
        'billing_address': address,
        'basket_items': basket_items
    }

    # 6. Iyzico API'sini çağır
    try:
        checkout_form_initialize = iyzipay.CheckoutFormInitialize().create(iyzi_request, options)
    except Exception as e:
        return {"error": f"Iyzico API hatası: {str(e)}"}, 500

    # 7. Iyzico'dan cevabı al
    response_data = checkout_form_initialize.json()

    if response_data.get('status') == 'success':
        # Başarılıysa, ödeme linkini ve payment ID'yi frontend'e dön
        return {
            "message": "ödeme sayfası oluşturuldu",
            "payment_id": payment.id,
            "payment_page_url": response_data.get('paymentPageUrl'),  # <-- YENİ!
            "payment_status": "pending"
        }, 201  # 201 (Created) - Ödeme talebi oluşturuldu
    else:
        # Başarısızsa, oluşturduğumuz 'pending' payment'ı geri al (sil)
        db.session.delete(payment)
        db.session.commit()
        return {
            "error": "Iyzico ile ödeme başlatılamadı",
            "iyzico_error": response_data.get('errorMessage')
        }, 500


@bp.get("/<int:group_id>")
def get_group_detail(group_id):
    """
    Tek bir grubun detayını döner (üyeler dahil).
    (Bu fonksiyonda bir değişiklik yok)
    """
    group = Group.query.get(group_id)
    if not group or not group.is_active:
        return {"error": "grup bulunamadı veya pasif"}, 404

    return group.to_dict(include_members=True), 200