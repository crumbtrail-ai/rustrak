FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
COPY outside.py /outside.py
EXPOSE 8080
CMD ["python", "-u", "/outside.py"]
