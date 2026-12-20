# Trixie for linux/amd64
FROM python:3.15-slim@sha256:65a65fc7b30b06cb6df4930fd4650697cb23f4c2698ab81fc87e4b031bc36928 AS base

RUN apt-get -qq update && apt-get -qqy install libpq-dev
RUN pip install --upgrade pip

WORKDIR /sambo

COPY sambo-0.0.1-py3-none-any.whl .

RUN pip install sambo-0.0.1-py3-none-any.whl
RUN python -m compileall -q /usr/local/lib/python3.15/site-packages
RUN rm sambo-0.0.1-py3-none-any.whl

ENV STATIC_ROOT=/sambo/static

VOLUME ${STATIC_ROOT}
