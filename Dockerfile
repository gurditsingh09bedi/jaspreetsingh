FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DEBUG=false PORT=8000
VOLUME ["/app/data", "/app/uploads"]
EXPOSE 8000
CMD ["sh", "-c", "python seed.py && python run.py"]
