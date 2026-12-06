import axios from "axios";

const BASE = `${process.env.REACT_APP_BACKEND_URL}/api/sat`;

export const startAttempt = (payload) => axios.post(`${BASE}/attempts`, payload).then((r) => r.data);
export const getModule = (id) => axios.get(`${BASE}/attempts/${id}/module`).then((r) => r.data);
export const submitModule = (id, answers) =>
  axios.post(`${BASE}/attempts/${id}/submit`, { answers }).then((r) => r.data);

const adm = (token) => ({ headers: { "X-Admin-Token": token } });
export const adminImport = (token, questionsFile, figureFiles) => {
  const fd = new FormData();
  fd.append("questions", questionsFile);
  figureFiles.forEach((f) => fd.append("figures", f));
  return axios.post(`${BASE}/admin/import`, fd, adm(token)).then((r) => r.data);
};
export const adminAttempts = (token) => axios.get(`${BASE}/admin/attempts`, adm(token)).then((r) => r.data);
export const adminTests = (token) => axios.get(`${BASE}/admin/tests`, adm(token)).then((r) => r.data);
