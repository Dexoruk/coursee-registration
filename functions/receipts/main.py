"""Generate a private, idempotent confirmation PDF from a Pub/Sub CloudEvent."""

import base64
import json
import logging
import os
from io import BytesIO
from threading import local

import functions_framework
from google.api_core.exceptions import PreconditionFailed
from google.cloud import storage
from reportlab.pdfgen.canvas import Canvas


_worker = local()


def receipt_bucket():
    if not hasattr(_worker, "bucket"):
        _worker.bucket = storage.Client().bucket(os.environ["RECEIPT_BUCKET"])
    return _worker.bucket


def receipt_pdf(event):
    output = BytesIO()
    pdf = Canvas(output)
    pdf.setTitle("Course registration confirmation")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(60, 770, "Course registration confirmation")
    pdf.setFont("Helvetica", 12)
    for index, (label, value) in enumerate((
        ("Action", event["action"].title()),
        ("Registration", event["registrationId"]),
        ("Course", event["courseCode"]),
        ("Section", event["sectionId"]),
        ("Status", event["status"]),
    )):
        pdf.drawString(60, 730 - 22 * index, f"{label}: {value}")
    pdf.save()
    return output.getvalue()


@functions_framework.cloud_event
def create_receipt(cloud_event):
    try:
        message = base64.b64decode(cloud_event.data["message"]["data"], validate=True)
        event = json.loads(message)
        registration_id = int(event["registrationId"])
        action = event["action"]
        if registration_id <= 0 or action not in ("register", "drop"):
            raise ValueError("Invalid receipt identity")
        contents = receipt_pdf(event)
    except (KeyError, TypeError, ValueError):
        logging.exception("Receipt event is invalid")
        return

    # The object key identifies the logical event. A retry cannot overwrite it.
    blob = receipt_bucket().blob(
        f"{registration_id}/{action}.pdf"
    )
    try:
        blob.upload_from_string(
            contents, content_type="application/pdf", if_generation_match=0
        )
    except PreconditionFailed:
        logging.info("Receipt already exists for registration %s (%s)", registration_id, action)
