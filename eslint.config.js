import js from "@eslint/js";
import globals from "globals";

export default [
  js.configs.recommended,
  {
    languageOptions: { ecmaVersion: 2022, sourceType: "module" },
    rules: { "no-unused-vars": "warn", "no-console": "off" },
  },
  {
    files: ["backend/**/*.js"],
    languageOptions: { globals: globals.node },
  },
  {
    files: ["frontend/**/*.js"],
    languageOptions: { globals: globals.browser, sourceType: "script" },
  },
];
