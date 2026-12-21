const fs = require("node:fs")
process.chdir(__dirname)
fs.copyFileSync("Viewer.html", "Compare.html")
