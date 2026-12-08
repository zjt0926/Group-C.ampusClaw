# 多阶段构建：builder 产出依赖 wheel 与字节码，runtime 只带运行所需产物。
# 最终镜像不含 app 源码（仅 .pyc）、不含构建工具与 wheel，密钥全部运行时注入。
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

COPY requirements.txt .
RUN python -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt \
    && python -m pip wheel --no-cache-dir --wheel-dir /wheels "pip==26.3" "setuptools==84.2.1"

COPY app ./app
COPY migrations ./migrations
RUN python -m compileall -q -b app migrations \
    && find app -name '*.py' -delete


FROM python:3.11-slim AS runtime

ARG GIT_SHA=unknown
LABEL org.opencontainers.image.revision="${GIT_SHA}" \
      org.opencontainers.image.title="campusclaw" \
      org.opencontainers.image.description="CampusClaw 班级 AI 学科助手"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system campusclaw \
    && useradd --system --gid campusclaw --home-dir /app --shell /usr/sbin/nologin campusclaw

COPY --from=builder /wheels /wheels
COPY requirements.txt .
RUN python -m pip install --no-index --find-links=/wheels --upgrade "pip==26.3" "setuptools==84.2.1" \
    && python -m pip install --no-index --find-links=/wheels -r requirements.txt \
    && rm -rf /wheels

# app 只复制编译后的 .pyc；模板与静态资源是运行时数据，不是源码
COPY --from=builder /build/app /app/app
COPY --from=builder /build/migrations /app/migrations
COPY alembic.ini .
COPY docker/entrypoint.sh /app/docker/entrypoint.sh
RUN sed -i 's/\r$//' /app/docker/entrypoint.sh \
    && chmod +x /app/docker/entrypoint.sh \
    && chown -R campusclaw:campusclaw /app

USER campusclaw

EXPOSE 8000

ENTRYPOINT ["/app/docker/entrypoint.sh"]
CMD ["gunicorn", "-w", "2", "--threads", "4", "-b", "0.0.0.0:8000", "--timeout", "180", "app.wsgi:app"]
