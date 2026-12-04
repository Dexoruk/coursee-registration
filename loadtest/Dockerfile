FROM python:3.12-slim
WORKDIR /work
RUN pip install --no-cache-dir locust==2.46.7
COPY quick_add.py seed_opening.py ./
USER 10001:10001
ENTRYPOINT ["locust", "-f", "/work/quick_add.py"]
