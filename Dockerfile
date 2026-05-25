FROM python:3.11-slim

WORKDIR /app

ENV TZ=Asia/Shanghai
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data/raw data/staging data/backtest

EXPOSE 8501

CMD ["python", "main.py", "--mode", "live"]
