import axios from "axios";
const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE + "/api" });

export const getSession = () => api.get("/session").then(r=>r.data);
export const getPortfolio = (userId:number) => api.get(`/portfolio/${userId}`).then(r=>r.data);

export const addUser = (p:{name:string;email:string;password:string}) =>
  api.post("/users", p).then(r=>r.data);

export const login = (p:{name:string;password:string}) =>
  api.post("/login", p).then(r=>r.data);

export const deposit = (p:{userId:number;amount:number}) =>
  api.post("/deposit", p).then(r=>r.data);

export const withdraw = (p:{userId:number;amount:number}) =>
  api.post("/withdraw", p).then(r=>r.data);

export const resetAll = (p:{name:string;password:string}) =>
  api.post("/reset", p).then(r=>r.data);

export const respondPrompt = (p:{promptId:number; decision:"yes"|"no"}) =>
  api.post("/prompts/respond", p).then(r=>r.data);

export default api;
