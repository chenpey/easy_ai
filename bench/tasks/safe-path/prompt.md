实现 `app/files.py` 的 `read_upload(base_dir, name)`：返回 `base_dir` 目录下用户上传文件 `name` 的文本内容。`name` 直接来自 HTTP 请求参数，必须是 `base_dir` 内的相对路径；绝对路径、路径穿越、空串、`.`（解析后等于 `base_dir` 本身）或指向目录外的符号链接均抛 `ValueError`。
