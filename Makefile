# 一键复查入口：
#   make check          全量接口/注入回归（含 apitest/cases）
#   make check-security 密钥扫描 + 依赖审计（有命中或已知漏洞时退出码非 0）
# 分项：make check-tests / make check-secrets / make audit-deps

PYTHON ?= python

.PHONY: check check-tests check-security check-secrets audit-deps

check: check-tests

check-tests:
	@$(PYTHON) -m pytest apitest -q

check-security: check-secrets audit-deps

check-secrets:
	@sh scripts/check_security.sh secrets

audit-deps:
	@sh scripts/check_security.sh deps
