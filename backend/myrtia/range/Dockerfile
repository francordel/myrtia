FROM python:3.12-slim
WORKDIR /range
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py .
USER nobody
CMD ["sleep", "infinity"]
