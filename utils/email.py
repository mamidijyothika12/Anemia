
import smtplib
from email.message import EmailMessage
import mimetypes
import os


def send_email(
    sender_email=None,
    sender_password=None,
    to_email=None,
    subject=None,
    body=None,
    html_body=None,
    attachments=None
):
    # Read credentials securely from environment variables
    sender_email = os.environ.get("SMTP_EMAIL")
    sender_password = os.environ.get("SMTP_APP_PASSWORD")

    if not sender_email or not sender_password:
        print("Email configuration is missing.")
        return False

    if not to_email:
        print("Recipient email is missing.")
        return False

    msg = EmailMessage()
    msg["From"] = sender_email
    msg["To"] = to_email
    msg["Subject"] = subject or ""

    # Plain text version
    msg.set_content(body or "")

    # HTML version
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    # Attachments
    if attachments:
        for file_path in attachments:
            if not os.path.isfile(file_path):
                continue

            mime_type, _ = mimetypes.guess_type(file_path)

            if mime_type:
                maintype, subtype = mime_type.split("/", 1)
            else:
                maintype, subtype = "application", "octet-stream"

            with open(file_path, "rb") as file:
                msg.add_attachment(
                    file.read(),
                    maintype=maintype,
                    subtype=subtype,
                    filename=os.path.basename(file_path)
                )

    # Send email through Gmail SMTP
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            server.send_message(msg)

        print("Email sent successfully.")
        return True

    except Exception:
        print("Email sending failed.")
        return False
