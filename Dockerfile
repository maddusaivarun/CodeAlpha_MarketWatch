FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py index.html ./
RUN mkdir data && chown 10001 data
USER 10001
ENV BIND=0.0.0.0
CMD ["python","app.py"]
