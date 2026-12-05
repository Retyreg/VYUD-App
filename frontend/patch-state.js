import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const filePath = path.join(__dirname, "build", "server", "chunks", "chunks", "state.svelte.js-DOR6GFUQ.js");

if (!fs.existsSync(filePath)) {
    console.error("File not found:", filePath);
    process.exit(1);
}

let content = fs.readFileSync(filePath, "utf8");

// Replace the entire if-else block that uses $state.raw() with Svelte 4 compatible implementation
const replacement = `// Svelte 4 compatible state implementation
import { writable } from 'svelte/store';

const createState = (initial) => {
    const store = writable(initial);
    return {
        get current() { return store.get(); },
        set current(value) { store.set(value); },
        subscribe: store.subscribe
    };
};

const is_legacy = true;
const placeholder_url = "a:";
if (is_legacy) {
  ({
    url: new URL(placeholder_url)
  });
} else {
  new class Page {
    data = createState({});
    form = createState(null);
    error = createState(null);
    params = createState({});
    route = createState({ id: null });
    state = createState({});
    status = createState(-1);
    url = createState(new URL(placeholder_url));
  }();
  new class Navigating {
    current = createState(null);
  }();
  new class Updated {
    current = createState(false);
  }();
}
`;

// Pattern: match from "const is_legacy = onMount" to "//# sourceMappingURL="
const pattern = /const is_legacy = onMount\.toString\(\)\.includes\("\$\$"\) \|\| \/function \w+\(\) \{\}\/\.test\(onMount\.toString\(\)\);[\s\S]*?\/\/# sourceMappingURL=/;
content = content.replace(pattern, replacement + "\n//# sourceMappingURL=");

fs.writeFileSync(filePath, content);
console.log("Patched state.svelte.js successfully");