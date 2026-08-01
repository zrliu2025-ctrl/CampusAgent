import fs from "node:fs/promises";
import { FileBlob, PresentationFile } from "@oai/artifact-tool";

const base = "/Users/moon/Workspaces/项目文件/01-echo/程序代码/CampusAgent/.codex-work/ppt-merge";
const source = `${base}/echo-inspect/template-starter.pptx`;
const output = "/Users/moon/Workspaces/项目文件/01-echo/程序代码/CampusAgent/output/CampusAgent-参赛汇报-综合版.pptx";
const renderDir = `${base}/final-render`;
const layoutDir = `${base}/final-layout`;

async function writeBlob(path, blob) {
  await fs.writeFile(path, new Uint8Array(await blob.arrayBuffer()));
}

function preservePlacement(image) {
  return {
    frame: image.frame,
    crop: image.crop,
    fit: image.fit,
    geometry: image.geometry,
    borderRadius: image.borderRadius,
    rotation: image.rotation,
    flipHorizontal: image.flipHorizontal,
    flipVertical: image.flipVertical,
    lockAspectRatio: image.lockAspectRatio,
  };
}

function restorePlacement(image, state) {
  image.frame = state.frame;
  image.crop = state.crop;
  image.fit = state.fit ?? "cover";
  image.geometry = state.geometry;
  image.borderRadius = state.borderRadius;
  image.rotation = state.rotation;
  image.flipHorizontal = state.flipHorizontal;
  image.flipVertical = state.flipVertical;
  image.lockAspectRatio = state.lockAspectRatio;
}

async function replaceImage(image, file, alt) {
  const state = preservePlacement(image);
  const bytes = new Uint8Array(await fs.readFile(file));
  image.replace({ blob: bytes, contentType: "image/png", alt, fit: "cover" });
  restorePlacement(image, state);
}

const presentation = await PresentationFile.importPptx(await FileBlob.load(source));

await replaceImage(
  presentation.slides.items[6].images.items[0],
  `${base}/v5-product-overview.png`,
  "CampusAgent 产品工作台、个人 Agent 与组织协作界面",
);
await replaceImage(
  presentation.slides.items[7].images.items[0],
  `${base}/v5-private-input.png`,
  "用户在私有界面确认授权并提交真实约束",
);
await replaceImage(
  presentation.slides.items[7].images.items[1],
  `${base}/v5-agent-result.png`,
  "Agent 形成候选结果并交回用户确认",
);

presentation.slides.items[6].speakerNotes.setText(
  "演示第一步：用户进入个人工作台，在私有界面表达目标与真实限制，确认 Agent 的理解后再授权代表。\n\n[Sources]\n- CampusAgent_PPT_v5.pdf，第 5、7 页（用户提供）\n- CampusAgent 本地项目 README.md 与产品文档",
);
presentation.slides.items[7].speakerNotes.setText(
  "演示第二步：Agent 在授权边界内生成候选并参与协作；结果必须回到真人接受、拒绝或继续协商。\n\n[Sources]\n- CampusAgent_PPT_v5.pdf，第 7 页（用户提供）\n- CampusAgent 本地项目 README.md 与产品文档",
);

await fs.mkdir(renderDir, { recursive: true });
await fs.mkdir(layoutDir, { recursive: true });
for (const [index, slide] of presentation.slides.items.entries()) {
  const stem = `slide-${String(index + 1).padStart(2, "0")}`;
  await writeBlob(`${renderDir}/${stem}.png`, await presentation.export({ slide, format: "png", scale: 1.5 }));
  await fs.writeFile(`${layoutDir}/${stem}.layout.json`, await (await slide.export({ format: "layout" })).text());
}
await writeBlob(`${base}/final-montage.webp`, await presentation.export({ format: "webp", montage: true, scale: 1 }));
await (await PresentationFile.exportPptx(presentation)).save(output);

const inspect = await presentation.inspect({ kind: "slide,textbox,shape,image,notes,layout", maxChars: 40000 });
await fs.writeFile(`${base}/final-inspect.ndjson`, inspect.ndjson);
console.log(output);
