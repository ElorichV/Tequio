// Copia el ABI compilado a packages/shared (abi/*.json y src/abi.ts).
const fs = require("fs");
const path = require("path");

const artifact = require("../artifacts/contracts/TequioRegistry.sol/TequioRegistry.json");
const shared = path.join(__dirname, "..", "..", "packages", "shared");
fs.mkdirSync(path.join(shared, "abi"), { recursive: true });
fs.writeFileSync(path.join(shared, "abi", "TequioRegistry.json"), JSON.stringify(artifact.abi, null, 2) + "\n");
fs.writeFileSync(
  path.join(shared, "src", "abi.ts"),
  "// Generado por contracts/scripts/export-abi.js. No editar a mano.\n" +
    `export const TEQUIO_REGISTRY_ABI = ${JSON.stringify(artifact.abi, null, 2)} as const;\n`
);
console.log("ABI exportado a packages/shared/abi/TequioRegistry.json");
