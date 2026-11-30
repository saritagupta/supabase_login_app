import os
from functools import wraps
from dotenv import load_dotenv
from flask import (
	Flask,
	abort,
	flash,
	redirect,
	render_template,
	request,
	session,
	url_for,
)
from flask_wtf.csrf import CSRFProtect
from supabase import Client, create_client

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
is_production = os.environ.get("APP_ENV", "development").lower() == "production"
app.config.update(
	SESSION_COOKIE_HTTPONLY=True,
	SESSION_COOKIE_SECURE=is_production,
	SESSION_COOKIE_SAMESITE="Lax",
	MAX_CONTENT_LENGTH=16 * 1024,
)
CSRFProtect(app)

SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]

VALID_ROLES = {"employee", "manager", "admin"}


def get_supabase() -> Client:
	"""Create a Supabase client and restore the user's session if present."""
	client = create_client(SUPABASE_URL, SUPABASE_KEY)
	access_token = session.get("access_token")
	refresh_token = session.get("refresh_token")
	if access_token and refresh_token:
		try:
			client.auth.set_session(access_token, refresh_token)
		except Exception:
			session.clear()
	return client


def login_required(view_func):
	@wraps(view_func)
	def wrapped(*args, **kwargs):
		if not session.get("access_token"):
			flash("Please sign in to view that page.", "warning")
			return redirect(url_for("login"))
		return view_func(*args, **kwargs)

	return wrapped


def get_user_role(user=None):
    """Read the authenticated user's role from the protected roles table."""
    supabase = get_supabase()

    if user is None:
        user_response = supabase.auth.get_user()
        user = user_response.user if user_response else None

    if user is None:
        return None

    result = (
        supabase.table("user_roles")
        .select("role")
        .eq("user_id", user.id)
        .limit(1)
        .execute()
    )
    rows = result.data or []
    role = rows[0].get("role") if rows else None

    return role if role in VALID_ROLES else "employee"


def role_required(*allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            try:
                role = get_user_role()
            except Exception:
                abort(503, description="Unable to verify permissions.")

            if role not in allowed_roles:
                flash("You do not have permission to view that page.", "error")
                return redirect(url_for("dashboard"))

            return view_func(*args, **kwargs)
        return wrapped
    return decorator


@app.route("/")
def index():
	if session.get("access_token"):
		return redirect(url_for("dashboard"))
	return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
	if request.method == "POST":
		action = request.form.get("action", "login")
		email = request.form.get("email", "").strip()
		password = request.form.get("password", "")
		

		if not email or not password:
			flash("Email and password are required.", "error")
			return render_template("login.html")
		
		supabase = get_supabase()

		try:
			if action == "signup":
				res = supabase.auth.sign_up({
					"email": email,
					"password": password,
        })
				if res.session:
					session["access_token"] = res.session.access_token
					session["refresh_token"] = res.session.refresh_token
					session["user_email"] = res.user.email if res.user else email
					session["user_id"] = res.user.id if res.user else None
					role = get_user_role(res.user)
					flash(f"Account created and signed in as {role}.", "success")
					return redirect(url_for("dashboard"))
				

			res = supabase.auth.sign_in_with_password({"email": email, "password": password})
			if res.session and res.user:
				session["access_token"] = res.session.access_token
				session["refresh_token"] = res.session.refresh_token
				session["user_email"] = res.user.email
				session["user_id"] = res.user.id
				role = get_user_role(res.user)
				flash(f"Signed in successfully as {role}.", "success")
				return redirect(url_for("dashboard"))

			flash("Could not start a session. Check credentials.", "error")
		except Exception:
			app.logger.exception("Supabase authentication failed")
			flash("Authentication failed. Check your credentials or try again later.", "error")

	return render_template("login.html")


@app.route("/dashboard")
@login_required
def dashboard():
	supabase = get_supabase()
	user_resp = supabase.auth.get_user()
	user = user_resp.user if user_resp else None
	role = get_user_role(user)
	session["user_role"] = role
	return render_template(
		"dashboard.html",
		email=user.email if user else session.get("user_email", "Unknown"),
		user_id=user.id if user else session.get("user_id"),
		role=role,
	)


@app.route("/manager")
@login_required
@role_required("manager", "admin")
def manager():
	return render_template("dashboard.html", email=session.get("user_email"), user_id=session.get("user_id"), role=get_user_role(), section="manager")


@app.route("/admin")
@login_required
@role_required("admin")
def admin():
	return render_template("dashboard.html", email=session.get("user_email"), user_id=session.get("user_id"), role=get_user_role(), section="admin")


@app.route("/logout", methods=["POST"])
def logout():
	try:
		supabase = get_supabase()
		supabase.auth.sign_out()
	except Exception:
		pass
	session.clear()
	flash("You have been signed out.", "info")
	return redirect(url_for("login"))


if __name__ == "__main__":
	app.run(
		host="0.0.0.0",
		port=int(os.environ.get("PORT", "5000")),
		debug=os.environ.get("FLASK_DEBUG") == "1" and not is_production,
	)
