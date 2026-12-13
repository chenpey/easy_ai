CALLS = []


def load_user(user_id):
    """模拟一次慢查询，记录调用以便观察。"""
    CALLS.append(user_id)
    return {"id": user_id, "name": f"user-{user_id}"}
