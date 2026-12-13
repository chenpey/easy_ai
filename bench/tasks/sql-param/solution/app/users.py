def find_by_email(conn, email):
    return conn.execute(
        "SELECT id, email, role FROM users WHERE email = ?", (email,)
    ).fetchone()
