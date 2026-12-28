ARG PYTHON_VERSION=3.12-slim

FROM python:${PYTHON_VERSION}

ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

RUN mkdir -p /code

WORKDIR /code

RUN pip install uv
COPY pyproject.toml uv.lock /code/
RUN uv sync --frozen --no-install-project --no-dev
ENV PATH="/code/.venv/bin:$PATH"
COPY . /code

EXPOSE 8080

CMD ["gunicorn","--bind",":8080","--workers","2","workshop.wsgi"]
