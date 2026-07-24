.PHONY: setup run test lint format clean

# 依存関係のインストール(.venv を作成)
setup:
	uv sync

# GUIアプリを起動
run:
	uv run comment-analyzer

# テストを実行
test:
	uv run pytest

# Lintチェック
lint:
	uv run ruff check .
	uv run ruff format --check .

# コード整形
format:
	uv run ruff format .
	uv run ruff check --fix .

# 生成物を削除
clean:
	rm -rf .venv .pytest_cache .ruff_cache dist build
	find . -type d -name __pycache__ -exec rm -rf {} +
