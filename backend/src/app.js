import express from "express";
import healthRouter from "./routes/health.js";
import weatherRouter from "./routes/weather.js";
import { notFound, errorHandler } from "./middleware/errorHandler.js";

const app = express();
app.disable("x-powered-by");
app.use(express.static("frontend"));
app.use(healthRouter);
app.use(weatherRouter);
app.use(notFound);
app.use(errorHandler);
export default app;
