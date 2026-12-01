# Day 8 supervisor-led agent team

The December 1 afternoon practical extended the bakery example from Day 7.
The instructor asked students to run the supplied VS Code project with their
own Groq key. This folder records the lesson while the updated classroom
source files are pending.

## How the team works

| Request or state | Next action |
| --- | --- |
| Customer asks about opening hours or prices | Sales and support consult the available facts and return an answer. |
| Customer describes an order in ordinary language | Sales extracts the details and asks for missing information. |
| A complete order is ready | The graph pauses for the owner to review the details and price. |
| Owner approves | Operations saves the order and prepares an invoice. |
| Owner declines | The graph returns a decline message. |
| Owner requests a promotion | Marketing prepares a draft for review before publication. |

Each specialist returns control to the supervisor. Shared state carries the
message, reply, order, decision, invoice, post, completed steps and next step.
Timestamped logs let the operator follow a request to the step where it failed.
The demo used Chroma for approved orders. The instructor described Telegram
and Google Sheets as topics for the following session.

## Classroom verification

The updated files announced in class were `app.py`, `team.py`, `agents.py`
and `tools.py`. Keep the local Groq key private. Once the files are available,
exercise the FAQ, incomplete order, approved order, declined order and
marketing draft paths. Check the log, invoice and saved record for the
approved path, and confirm that a declined order creates no order record.

## Application to AutoMate AI

A renter asking about kilometre limits belongs with support. A request for
an automatic hatchback on specific dates belongs with sales. The owner
reviews the proposed booking, and operations rechecks the calendar before
confirming it. A weekend promotion is a separate draft for the owner.
These are rental equivalents of the classroom roles.
