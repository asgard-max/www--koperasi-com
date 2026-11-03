import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../lib/api";

const Ctx = createContext(null);

export function AuthProvider({ children }) {
  const [state, setState] = useState(undefined);

  const load = useCallback(async () => {
    if (!localStorage.getItem("kop_token")) {
      setState(null);
      return;
    }
    try {
      const { data } = await api.get("/auth/me");
      setState(data);
    } catch (e) {
      setState(null);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const login = async (email, password, access_code) => {
    const { data } = await api.post("/auth/login", { email, password, access_code });
    localStorage.setItem("kop_token", data.token);
    await load();
  };
  const logout = () => {
    localStorage.removeItem("kop_token");
    setState(null);
  };
  const isRoot = state?.user?.role === "admin_utama";
  const can = (k) => isRoot || !!state?.user?.menus?.includes(k);

  return (
    <Ctx.Provider value={{ ...(state || {}), ready: state !== undefined, authed: !!state, login, logout, reload: load, can, isRoot }}>
      {children}
    </Ctx.Provider>
  );
}

export const useAuth = () => useContext(Ctx);
