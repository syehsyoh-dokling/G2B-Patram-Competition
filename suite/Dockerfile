# One image for all modules; compose.yml gives each container its own command.
FROM python:3.13-slim
WORKDIR /app
COPY suite/requirements.txt suite/requirements.txt
COPY track4/requirements.txt track4/requirements.txt
COPY track2/requirements.txt track2/requirements.txt
RUN pip install --no-cache-dir -r suite/requirements.txt -r track4/requirements.txt -r track2/requirements.txt
COPY patram_orch patram_orch
COPY engines engines
COPY track1 track1
COPY track2 track2
COPY track3 track3
COPY track4 track4
COPY suite suite
RUN useradd --create-home app && mkdir /data && chown app /data
USER app
ENV PYTHONPATH=/app PYTHONUTF8=1 SUITE_DATA=/data
