DEMO_EMAIL_DOMAIN = "demo.concert-town.local"
DEMO_ORGANIZER_EMAIL = f"organizer@{DEMO_EMAIL_DOMAIN}"
DEMO_CUSTOMER_EMAIL = f"customer@{DEMO_EMAIL_DOMAIN}"
HIDDEN_PARTICIPANT = {
    "email": f"hidden@{DEMO_EMAIL_DOMAIN}",
    "first_name": "Hidden",
    "last_name": "visitor",
}


def is_demo_email(email):
    return email.lower().endswith(f"@{DEMO_EMAIL_DOMAIN}")


def is_demo_account(user):
    return bool(user.is_authenticated and is_demo_email(user.email))
