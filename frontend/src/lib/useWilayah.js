import { useEffect, useState } from "react";
import { api } from "./api";

export default function useWilayah() {
  const [list, setList] = useState([]);
  useEffect(() => {
    const load = () => api.get("/wilayah").then((r) => setList(r.data)).catch(() => {});
    load();
    const t = setInterval(load, 20000);
    window.addEventListener("focus", load);
    return () => {
      clearInterval(t);
      window.removeEventListener("focus", load);
    };
  }, []);
  return list;
}
