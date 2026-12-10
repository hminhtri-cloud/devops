FROM node:24-alpine
WORKDIR /app
COPY --chown=node:node shared ./shared
COPY --chown=node:node catalog ./catalog
USER node
ENV PORT=8080 NODE_ENV=production
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 CMD ["node", "-e", "fetch('http://127.0.0.1:8080/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
CMD ["node", "catalog/server.mjs"]
