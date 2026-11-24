import fs from 'fs';
import path from 'path';
import fontnik from 'fontnik';

const fontPath = '/home/songwp/.fonts/ibm-plex/ibm-plex/ibm-plex-sans/IBMPlexSans-Regular.ttf';
const font = fs.readFileSync(fontPath);
const outDir = path.join(process.cwd(), 'fonts', 'IBM Plex Sans');
fs.mkdirSync(outDir, { recursive: true });

const ranges = [[0, 255], [256, 511]];
for (const [start, end] of ranges) {
  await new Promise((resolve, reject) => {
    fontnik.range({ font, start, end }, (err, buf) => {
      if (err) return reject(err);
      fs.writeFileSync(path.join(outDir, `${start}-${end}.pbf`), buf);
      console.log(`${start}-${end}`, buf.length);
      resolve();
    });
  });
}
