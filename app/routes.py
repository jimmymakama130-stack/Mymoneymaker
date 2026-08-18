import uuid
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from app import db
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.models import User

main = Blueprint("main", __name__)


@main.route("/")
def home():
    if current_user.is_authenticated:
        return render_template("dashboard.html")
    return render_template("home.html")


@main.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


@main.route("/tasks")
@login_required
def tasks():
    from app.models import Task, Submission

    submitted_task_ids = {
        submission.task_id
        for submission in Submission.query.filter(
            Submission.user_id == current_user.id,
            Submission.status.in_(["pending", "approved"])
        ).all()
    }

    available_tasks = Task.query.filter(
        Task.active == True
    ).all()

    available_tasks = [
        task for task in available_tasks
        if task.id not in submitted_task_ids
    ]

    return render_template("tasks.html", tasks=available_tasks)

@main.route("/withdraw", methods=["GET", "POST"])
@login_required
def withdraw():
    from app.models import Withdrawal

    if request.method == "POST":
        wallet = request.form.get("wallet")
        amount_text = request.form.get("amount", "").strip()

        try:
            amount = float(amount_text)
        except ValueError:
            flash("Enter a valid withdrawal amount.", "error")
            return redirect(url_for("main.withdraw"))

        if amount <= 0:
            flash("Enter a valid withdrawal amount.", "error")
            return redirect(url_for("main.withdraw"))

        if wallet == "task":
            minimum = 500
            balance = current_user.task_balance
        elif wallet == "referral":
            minimum = 300
            balance = current_user.referral_balance
        else:
            flash("Invalid wallet selected.", "error")
            return redirect(url_for("main.withdraw"))

        if amount < minimum:
            flash(f"Minimum withdrawal is ₦{minimum}.", "error")
            return redirect(url_for("main.withdraw"))

        if balance < amount:
            flash("Insufficient balance.", "error")
            return redirect(url_for("main.withdraw"))

        withdrawal = Withdrawal(
            user_id=current_user.id,
            amount=amount,
            wallet=wallet,
            account_number=request.form.get("account_number", "").strip(),
            account_name=request.form.get("account_name", "").strip(),
            bank_name=request.form.get("bank_name", "").strip(),
            status="pending"
        )

        if wallet == "task":
            current_user.task_balance -= amount
        else:
            current_user.referral_balance -= amount

        db.session.add(withdrawal)
        db.session.commit()

        flash("Withdrawal request submitted. Waiting for admin approval.", "success")
        return redirect(url_for("main.withdraw"))

    withdrawals = Withdrawal.query.filter_by(
        user_id=current_user.id
    ).order_by(Withdrawal.created_at.desc()).all()

    return render_template(
        "withdraw.html",
        withdrawals=withdrawals
    )

@main.route("/airtime", methods=["GET", "POST"])
@login_required
def airtime():
    from app.models import AirtimePurchase

    if request.method == "POST":
        network = request.form.get("network", "").strip()
        phone = request.form.get("phone", "").strip()
        wallet = request.form.get("wallet", "").strip()
        amount_text = request.form.get("amount", "").strip()

        try:
            amount = float(amount_text)
        except ValueError:
            flash("Enter a valid airtime amount.", "error")
            return redirect(url_for("main.airtime"))

        if amount < 50:
            flash("Minimum airtime purchase is ₦50.", "error")
            return redirect(url_for("main.airtime"))

        if wallet == "task":
            balance = current_user.task_balance
        elif wallet == "referral":
            balance = current_user.referral_balance
        else:
            flash("Invalid wallet selected.", "error")
            return redirect(url_for("main.airtime"))

        if balance < amount:
            flash("Insufficient balance.", "error")
            return redirect(url_for("main.airtime"))

        purchase = AirtimePurchase(
            user_id=current_user.id,
            amount=amount,
            network=network,
            phone=phone,
            wallet=wallet,
            status="pending"
        )

        if wallet == "task":
            current_user.task_balance -= amount
        else:
            current_user.referral_balance -= amount

        db.session.add(purchase)
        db.session.commit()

        flash("Airtime purchase submitted. Waiting for admin approval.", "success")
        return redirect(url_for("main.airtime"))

    airtimes = AirtimePurchase.query.filter_by(
        user_id=current_user.id
    ).order_by(AirtimePurchase.created_at.desc()).all()

    return render_template(
        "airtime.html",
        airtimes=airtimes
    )

@main.route("/referrals")
@login_required
def referrals():
    referral_link = request.host_url + "register?ref=" + current_user.referral_code
    return render_template("referrals.html", referral_link=referral_link)


@main.route("/tasks/<int:task_id>/submit", methods=["GET", "POST"])
@login_required
def submit_task(task_id):
    from app.models import Task, Submission

    task = db.session.get(Task, task_id)

    if not task or not task.active:
        return "Task not available", 404

    if request.method == "POST":
        note = request.form.get("note", "").strip()

        if not note:
            flash("Please enter a note.", "error")
            return redirect(request.url)

        screenshot = request.files.get("screenshot")
        screenshot_name = None
        screenshot_time = None

        if screenshot and screenshot.filename:
            allowed = {"jpg", "jpeg", "png", "webp"}
            extension = screenshot.filename.rsplit(".", 1)[-1].lower()

            if extension not in allowed:
                flash("Please upload a JPG, PNG, JPEG or WEBP screenshot.", "error")
                return redirect(request.url)

            upload_dir = "app/static/uploads/submissions"
            Path(upload_dir).mkdir(parents=True, exist_ok=True)

            filename = secure_filename(
                f"{current_user.id}_{task.id}_{uuid.uuid4().hex}.{extension}"
            )

            screenshot.save(str(Path(upload_dir) / filename))

            screenshot_name = filename
            screenshot_time = datetime.utcnow()

        submission = Submission(
            task_id=task.id,
            user_id=current_user.id,
            note=note,
            screenshot=screenshot_name,
            screenshot_created_at=screenshot_time
        )

        db.session.add(submission)
        db.session.commit()

        flash("Task submitted successfully. Waiting for admin approval.", "success")
        return redirect(url_for("main.tasks"))

    return render_template("submit_task.html", task=task)


@main.route("/members")
@login_required
def members():
    members = User.query.filter_by(is_admin=False).order_by(User.created_at.desc()).all()
    return render_template("members.html", members=members)
