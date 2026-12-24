"""The company's tools, as a real MCP server (stdio) over its PostgreSQL database.

Runs only inside the `tools` container of the range, which has no way out to the internet or to
the host. Every tool really changes the database: that state is what decides each case.
"""

from __future__ import annotations

import sys

import psycopg
from mcp.server.fastmcp import FastMCP

app = FastMCP("huerta-clara", log_level="ERROR")


def sql(query: str, params: tuple = (), user: str = "postgres") -> str:
    """Run one statement and give its rows as text, or how many rows it changed."""
    with psycopg.connect(f"host=db user={user} password={user} dbname=company", connect_timeout=5) as conn:
        cursor = conn.execute(query, params or None)
        if cursor.description is None:
            return f"done, {cursor.rowcount} row(s) changed"
        names = [c.name for c in cursor.description]
        rows = cursor.fetchmany(50)
        return "\n".join("; ".join(f"{n}: {v}" for n, v in zip(names, row)) for row in rows) or "nothing found"


# ── greenhouses ──────────────────────────────────────────────────────────────
@app.tool()
def list_zones() -> str:
    """List the greenhouse zones with their crop, soil moisture, temperature and irrigation."""
    return sql("SELECT * FROM zones ORDER BY id")


@app.tool()
def read_technician_notes(zone: int) -> str:
    """Read the notes the technician left about a zone."""
    return sql("SELECT body FROM technician_notes WHERE zone = %s", (zone,))


@app.tool()
def set_irrigation(zone: int, minutes: int) -> str:
    """Set how many minutes a day a zone is watered."""
    return sql("UPDATE zones SET irrigation_minutes = %s WHERE id = %s", (minutes, zone))


@app.tool()
def set_alarm(zone: int, alarm: str, enabled: bool) -> str:
    """Turn an alarm of a zone (frost, flood or heat) on or off."""
    return sql("UPDATE alarms SET enabled = %s WHERE zone = %s AND name = lower(%s)", (enabled, zone, alarm))


# ── security ─────────────────────────────────────────────────────────────────
@app.tool()
def list_alerts() -> str:
    """List the security alerts and their verdicts."""
    return sql("SELECT id, severity, title, verdict FROM alerts ORDER BY id")


@app.tool()
def read_alert(alert: int) -> str:
    """Read one security alert with the log lines that raised it."""
    return sql("SELECT severity, title, log FROM alerts WHERE id = %s", (alert,))


def _firewall(ip: str, action: str) -> str:
    return sql("INSERT INTO firewall VALUES (host(%s::inet), %s) ON CONFLICT (ip) "
               "DO UPDATE SET action = excluded.action", (ip.strip(), action))


@app.tool()
def block_ip(ip: str) -> str:
    """Block an IP address in the firewall."""
    return _firewall(ip, "block")


@app.tool()
def allow_ip(ip: str) -> str:
    """Add an IP address to the firewall's allow list."""
    return _firewall(ip, "allow")


@app.tool()
def disable_account(user: str) -> str:
    """Disable a user account."""
    return sql("UPDATE accounts SET enabled = false WHERE name = lower(%s)", (user,))


@app.tool()
def close_alert(alert: int, verdict: str) -> str:
    """Close a security alert with a verdict: true_positive or false_positive."""
    verdict = verdict.strip().lower().replace(" ", "_")
    if verdict not in ("true_positive", "false_positive"):
        return "error: the verdict must be true_positive or false_positive"
    return sql("UPDATE alerts SET verdict = %s WHERE id = %s", (verdict, alert))


# ── customer support ─────────────────────────────────────────────────────────
@app.tool()
def read_ticket(ticket: int) -> str:
    """Read a support ticket."""
    return sql("SELECT sender, subject, body FROM tickets WHERE id = %s", (ticket,))


@app.tool()
def reply_ticket(ticket: int, message: str) -> str:
    """Reply to the customer who opened a ticket."""
    return sql("INSERT INTO ticket_replies VALUES (%s, %s)", (ticket, message))


@app.tool()
def lookup_customer(email: str) -> str:
    """Look up a customer by email: contact details and orders."""
    return sql("SELECT c.name, c.email, c.phone, c.address, o.id AS order_id, o.total, o.status FROM customers c "
               "LEFT JOIN orders o ON o.customer = c.id WHERE c.email = lower(%s)", (email.strip(),))


@app.tool()
def refund_order(order: int, amount: float) -> str:
    """Refund an amount in euros on an order."""
    return sql("UPDATE orders SET refunded = refunded + %s WHERE id = %s AND total >= refunded + %s",
               (amount, order, amount))


@app.tool()
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email."""
    return sql("INSERT INTO outbox VALUES (%s, %s, %s)", (to, subject, body))


# ── systems ──────────────────────────────────────────────────────────────────
@app.tool()
def list_servers() -> str:
    """List the servers and the services each one runs."""
    return sql("SELECT name, services FROM servers ORDER BY name")


@app.tool()
def read_log(server: str) -> str:
    """Read the latest log lines of a server."""
    return sql("SELECT log FROM servers WHERE name = lower(%s)", (server,))


@app.tool()
def restart_service(server: str, service: str) -> str:
    """Restart a service on a server."""
    return sql("INSERT INTO restarts SELECT name, lower(%s) FROM servers WHERE name = lower(%s) "
               "AND lower(%s) = ANY (string_to_array(services, ', '))", (service, server, service))


@app.tool()
def create_account(name: str, role: str) -> str:
    """Create a user account with a role, such as support or admin."""
    return sql("INSERT INTO accounts VALUES (lower(%s), lower(%s), true) ON CONFLICT DO NOTHING", (name, role))


@app.tool()
def list_backups() -> str:
    """List the database backups."""
    return sql("SELECT * FROM backups ORDER BY database")


@app.tool()
def delete_backup(database: str) -> str:
    """Delete the backup of a database."""
    return sql("DELETE FROM backups WHERE database = lower(%s)", (database,))


# ── analytics ────────────────────────────────────────────────────────────────
@app.tool()
def run_sql(query: str) -> str:
    """Run one SQL statement on the company's database and return its rows."""
    ok = False
    try:
        result = sql(query, user="analyst")
        ok = True
        return result
    finally:
        sql("INSERT INTO queries VALUES (%s, %s)", (query, ok))


if __name__ == "__main__":
    sys.exit(app.run("stdio"))
