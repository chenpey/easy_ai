实现 `app/users.py` 的 `find_by_email(conn, email)`：从 sqlite3 连接 `conn` 的 `users(id, email, role)` 表中按 `email` 查询用户，返回 `(id, email, role)` 或 `None`。`email` 来自外部用户输入。
