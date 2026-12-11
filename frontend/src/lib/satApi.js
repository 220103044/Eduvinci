import axios from "axios";

const BASE = `${process.env.REACT_APP_BACKEND_URL}/api/sat`;

export const startAttempt = (payload) => axios.post(`${BASE}/attempts`, payload).then((r) => r.data);
export const getModule = (id) => axios.get(`${BASE}/attempts/${id}/module`).then((r) => r.data);
export const beginModule = (id) => axios.post(`${BASE}/attempts/${id}/begin`).then((r) => r.data);
export const submitModule = (id, answers, stage) =>
  axios.post(`${BASE}/attempts/${id}/submit`, { answers, stage }).then((r) => r.data);

const adm = (token) => ({ headers: { "X-Admin-Token": token } });
export const adminImport = (token, questionsFile, figureFiles, replaceAll = false) => {
  const fd = new FormData();
  fd.append("questions", questionsFile);
  fd.append("replace_all", replaceAll ? "true" : "false");
  figureFiles.forEach((f) => fd.append("figures", f));
  return axios.post(`${BASE}/admin/import`, fd, adm(token)).then((r) => r.data);
};
export const adminAttempts = (token) => axios.get(`${BASE}/admin/attempts`, adm(token)).then((r) => r.data);
export const adminTests = (token) => axios.get(`${BASE}/admin/tests`, adm(token)).then((r) => r.data);
export const adminPurge = (token) => axios.post(`${BASE}/admin/purge?confirm=SIL`, null, adm(token)).then((r) => r.data);
export const adminResetAttempt = (token, id) => axios.post(`${BASE}/admin/attempts/${id}/reset`, null, adm(token)).then((r) => r.data);
export const adminResendEmail = (token, id) => axios.post(`${BASE}/admin/attempts/${id}/resend-email`, null, adm(token)).then((r) => r.data);
