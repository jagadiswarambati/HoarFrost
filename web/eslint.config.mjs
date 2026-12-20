import nextCoreWebVitals from "eslint-config-next/core-web-vitals";
import jsxA11y from "eslint-plugin-jsx-a11y";

const eslintConfig = [
  ...nextCoreWebVitals,
  {
    rules: {
      ...jsxA11y.flatConfigs.recommended.rules,
      "react/no-danger": "error",
    },
  },
  {
    ignores: [".next/**", "out/**", "src/api/schema.d.ts", "next-env.d.ts"],
  },
];

export default eslintConfig;
