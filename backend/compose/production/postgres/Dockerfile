FROM docker.io/postgres:15@sha256:5d4ebd8c2a83b1322d09de54bbc5cf9aa452dad0437209204f6410603599b538

COPY ./compose/production/postgres/maintenance /usr/local/bin/maintenance
RUN chmod +x /usr/local/bin/maintenance/*
RUN mv /usr/local/bin/maintenance/* /usr/local/bin \
    && rmdir /usr/local/bin/maintenance
