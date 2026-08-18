from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app import db
from app.models import User, Task, Submission, Withdrawal, AirtimePurchase

admin = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required():
    if not current_user.is_authenticated or not current_user.is_admin:
        return False
    return True


@admin.before_request
def protect_admin():
    if not current_user.is_authenticated or not current_user.is_admin:
        return "Admin access required", 403


@admin.route("/")
def dashboard():
    users = User.query.order_by(User.created_at.desc()).all()
    withdrawals = Withdrawal.query.order_by(Withdrawal.created_at.desc()).all()
    airtimes = AirtimePurchase.query.order_by(AirtimePurchase.created_at.desc()).all()
    submissions = Submission.query.order_by(Submission.created_at.desc()).all()
    tasks = Task.query.order_by(Task.created_at.desc()).all()

    return render_template(
        "admin.html",
        users=users,
        withdrawals=withdrawals,
        airtimes=airtimes,
        submissions=submissions,
        tasks=tasks
    )


@admin.route("/users/<int:user_id>/ban")
def ban_user(user_id):
    user = db.session.get(User, user_id)

    if user and not user.is_admin:
        user.is_banned = True
        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/users/<int:user_id>/unban")
def unban_user(user_id):
    user = db.session.get(User, user_id)

    if user:
        user.is_banned = False
        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/tasks/create", methods=["GET", "POST"])
def create_task():
    if request.method == "POST":
        task = Task(
            title=request.form.get("title", "").strip(),
            description=request.form.get("description", "").strip(),
            link=request.form.get("link", "").strip(),
            reward=request.form.get("reward", "0"),
            workers=int(request.form.get("workers", "0")),
            active=True
        )

        db.session.add(task)
        db.session.commit()

        flash("Task created successfully.", "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("create_task.html")



@admin.route("/airtime")
def airtime_requests():
    airtimes = AirtimePurchase.query.order_by(
        AirtimePurchase.created_at.desc()
    ).all()
    return render_template("admin_airtime.html", airtimes=airtimes)


@admin.route("/withdrawals")
def withdrawal_requests():
    withdrawals = Withdrawal.query.order_by(
        Withdrawal.created_at.desc()
    ).all()
    return render_template("admin_withdrawals.html", withdrawals=withdrawals)


@admin.route("/submissions")
def task_submissions():
    submissions = Submission.query.order_by(
        Submission.created_at.desc()
    ).all()
    return render_template("admin_submissions.html", submissions=submissions)


@admin.route("/users")
def users():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin_users.html", users=users)

@admin.route("/submissions/<int:submission_id>/approve")
def approve_submission(submission_id):
    submission = db.session.get(Submission, submission_id)

    if not submission or submission.status != "pending":
        return redirect(url_for("admin.dashboard"))

    user = db.session.get(User, submission.user_id)
    task = db.session.get(Task, submission.task_id)

    submission.status = "approved"
    user.task_balance += task.reward

    if not user.first_task_completed:
        user.first_task_completed = True

        if user.referred_by and not user.referral_paid:
            referrer = db.session.get(User, user.referred_by)

            if referrer:
                referrer.referral_balance += 25
                user.referral_paid = True

    db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/submissions/<int:submission_id>/reject", methods=["POST"])
def reject_submission(submission_id):
    submission = db.session.get(Submission, submission_id)

    if submission and submission.status == "pending":
        submission.status = "rejected"
        submission.admin_reason = request.form.get("reason", "").strip()
        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/withdrawals/<int:withdrawal_id>/approve")
def approve_withdrawal(withdrawal_id):
    withdrawal = db.session.get(Withdrawal, withdrawal_id)

    if withdrawal and withdrawal.status == "pending":
        withdrawal.status = "approved"
        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/withdrawals/<int:withdrawal_id>/reject", methods=["POST"])
def reject_withdrawal(withdrawal_id):
    withdrawal = db.session.get(Withdrawal, withdrawal_id)

    if withdrawal and withdrawal.status == "pending":
        user = db.session.get(User, withdrawal.user_id)

        if withdrawal.wallet == "task":
            user.task_balance += withdrawal.amount
        else:
            user.referral_balance += withdrawal.amount

        withdrawal.status = "rejected"
        withdrawal.reason = request.form.get("reason", "").strip()

        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/airtime/<int:airtime_id>/approve")
def approve_airtime(airtime_id):
    airtime = db.session.get(AirtimePurchase, airtime_id)

    if airtime and airtime.status == "pending":
        airtime.status = "approved"
        db.session.commit()

    return redirect(url_for("admin.dashboard"))


@admin.route("/airtime/<int:airtime_id>/reject", methods=["POST"])
def reject_airtime(airtime_id):
    airtime = db.session.get(AirtimePurchase, airtime_id)

    if airtime and airtime.status == "pending":
        user = db.session.get(User, airtime.user_id)
        user.task_balance += airtime.amount

        airtime.status = "rejected"
        airtime.reason = request.form.get("reason", "").strip()

        db.session.commit()

    return redirect(url_for("admin.dashboard"))
