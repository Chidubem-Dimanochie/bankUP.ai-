import { io, Socket } from "socket.io-client";
const base = import.meta.env.VITE_API_BASE as string;
export const socket: Socket = io(base, { transports: ["websocket"] });
