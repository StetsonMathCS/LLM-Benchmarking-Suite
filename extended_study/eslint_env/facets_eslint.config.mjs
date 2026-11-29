// Written by facets_rescore.py. Rule sets used for the re-scoring of the JavaScript static checks.
import js from "@eslint/js";
import globals from "globals";
import security from "eslint-plugin-security";

const sourceType = process.env.FACETS_SOURCE_TYPE || "commonjs";

export default [
  js.configs.recommended,
  security.configs.recommended,
  { languageOptions: { ecmaVersion: "latest", sourceType, globals: { ...globals.node } } },
];
