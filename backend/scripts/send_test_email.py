from __future__ import annotations

import argparse
import os
import smtplib
from email.message import EmailMessage


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a test email to MailHog SMTP for Deckify ingestion")
    parser.add_argument("--to", dest="to_email", default=os.getenv("ADMIN_EMAIL", "admin@deckify.local"))
    parser.add_argument("--subject", default="Deckify MailHog CLI Test")
    parser.add_argument("--body", default="MailHog ingestion test from Deckify CLI script.")
    parser.add_argument("--no-attachments", action="store_true")
    args = parser.parse_args()

    smtp_host = os.getenv("SMTP_HOST", "mailhog")
    smtp_port = int(os.getenv("SMTP_PORT", "1025"))
    smtp_user = os.getenv("SMTP_USERNAME", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")

    message = EmailMessage()
    message["From"] = "Deckify Dev <noreply@deckify.local>"
    message["To"] = args.to_email
    message["Subject"] = args.subject
    message.set_content(args.body)
    message.add_alternative(f"<p>{args.body}</p>", subtype="html")

    if not args.no_attachments:
        message.add_attachment(
            b"department,metric,value\nfinance,revenue,120000\nops,csat,92\n",
            maintype="text",
            subtype="csv",
            filename="cli-ingestion-metrics.csv",
        )
        message.add_attachment(
            b"Deckify attachment processing test payload.",
            maintype="text",
            subtype="plain",
            filename="cli-ingestion-notes.txt",
        )

    with smtplib.SMTP(host=smtp_host, port=smtp_port, timeout=15) as smtp:
        if smtp_user:
            smtp.login(smtp_user, smtp_password)
        smtp.send_message(message)

    print(f"sent_to={args.to_email} smtp={smtp_host}:{smtp_port}")


if __name__ == "__main__":
    main()
