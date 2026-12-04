FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python seed_data.py --reset
EXPOSE 5000
CMD ["flask", "--app", "run", "run", "--host", "0.0.0.0"]
