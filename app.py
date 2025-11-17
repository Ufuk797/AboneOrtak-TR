from flask import Flask, jsonify, render_template, request
from config import Config
from models import db, User, Payment, Membership
from auth import bp as auth_bp
from groups import bp as groups_bp
from flask_jwt_extended import JWTManager
import os
import iyzipay


def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    # instance klasörü yoksa oluştur
    os.makedirs(app.instance_path, exist_ok=True)

    # DB + JWT init
    db.init_app(app)
    JWTManager(app)

    # blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(groups_bp)

    # ------------------ ROUTES ------------------ #

    @app.get("/")
    def root():
        return {"ok": True}

    @app.get("/ui")
    def ui():
        # templates/index.html
        return render_template("index.html")

    @app.get("/debug/users")
    def debug_users():
        users = [u.to_dict() for u in User.query.all()]
        return jsonify(users)

    @app.get("/debug/payments")
    def debug_payments():
        payments = [p.to_dict() for p in Payment.query.all()]
        return jsonify(payments)

    # === YENİ IYZICO WEBHOOK ROTASI ===
    @app.post("/payments/callback")
    def payment_callback():
        """
        Iyzico bu rotaya POST isteği atacak.
        Bu, ödemenin sonucunu bize bildirecek.
        """
        data = request.json
        iyzico_token = data.get("token")

        if not iyzico_token:
            return {"error": "token eksik"}, 400

        # Iyzico ayarlarını al
        options = {
            'api_key': app.config.get('IYZICO_API_KEY'),
            'secret_key': app.config.get('IYZICO_SECRET_KEY'),
            'base_url': app.config.get('IYZICO_BASE_URL')
        }

        # Gelen token ile ödeme detaylarını Iyzico'dan GÜVENLİ bir şekilde çek
        iyzi_request = {
            'locale': 'tr',
            'token': iyzico_token
        }

        try:
            checkout_form_result = iyzipay.CheckoutForm().retrieve(iyzi_request, options)
        except Exception as e:
            return {"error": f"Iyzico retrieve API hatası: {str(e)}"}, 500

        # Iyzico'dan gelen cevabı işle
        response_data = checkout_form_result.json()
        payment_status = response_data.get('paymentStatus')
        basket_id = response_data.get('basketId')  # Bu bizim Payment ID'miz

        if not basket_id:
            return {"error": "basketId bulunamadı"}, 400

        # Bizim veritabanımızdaki ödemeyi bul
        payment_id = int(basket_id)
        payment = Payment.query.get(payment_id)

        if not payment:
            return {"error": "ödeme kaydı bulunamadı"}, 404

        # --- ÖDEME BAŞARILI İSE ---
        if payment_status == 'SUCCESS' and payment.status == 'pending':

            # 1. Payment kaydını 'paid' yap
            payment.status = 'paid'
            payment.provider_ref = response_data.get('paymentId')  # Iyzico'nun ödeme ID'si

            # 2. Membership (Üyelik) oluştur
            existing_membership = Membership.query.filter_by(
                user_id=payment.user_id,
                group_id=payment.group_id,
                status="active"
            ).first()

            if not existing_membership:
                membership = Membership(
                    user_id=payment.user_id,
                    group_id=payment.group_id,
                    role="member",
                    status="active",
                )
                db.session.add(membership)

            db.session.commit()
            return {"status": "ok"}, 200

        # --- ÖDEME BAŞARISIZ İSE ---
        elif payment_status != 'SUCCESS' and payment.status == 'pending':
            # Ödeme başarısız oldu, kaydı 'failed' olarak işaretle
            payment.status = 'failed'
            payment.provider_ref = response_data.get('paymentId')
            db.session.commit()
            return {"status": "failed"}, 200

        # Zaten işlenmiş bir ödeme ise (örn: Iyzico callback'i tekrar denerse)
        elif payment.status == 'paid':
            return {"status": "ok", "message": "zaten işlenmiş"}, 200

        return {"error": "durum işlenemedi"}, 400

    # !!! DİKKAT: ESKİ MANUEL ONAY ROTASINI SİLDİK !!!
    # /payments/confirm/<int:payment_id> rotası artık burada yok.

    # ------------------------------------------- #

    with app.app_context():
        db.create_all()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)