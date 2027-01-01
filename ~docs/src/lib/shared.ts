export const appName = "Fresnel Lens Docs";
export const docsRoute = "/";

export const gitConfig = {
    user: "Nlkomaru",
    repo: "fresnel_lens",
};

export const githubUrl = `https://github.com/${gitConfig.user}/${gitConfig.repo}`;

const publicBase = import.meta.env.BASE_URL.replace(/\/+$/, "");

export const docsIndexUrl = `${publicBase}/api/docs.json`;
export const searchIndexUrl = `${publicBase}/api/search.json`;
export const reportUrl = `${publicBase}/typst/fresnel-lens-notes.pdf`;
