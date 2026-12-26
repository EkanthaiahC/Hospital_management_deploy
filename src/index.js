import { Container, getContainer } from "@cloudflare/containers";
import { env } from "cloudflare:workers";

export class Backend extends Container {
  defaultPort = 8000;
  sleepAfter = "10m";
  envVars = { DATABASE_URL: env.DATABASE_URL, SECRET_KEY: env.SECRET_KEY };
}

export default {
  fetch: (request, env) => getContainer(env.BACKEND).fetch(request)
};
