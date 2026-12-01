import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(page_title="Nzira | Seke Road Simulation", page_icon="🛣️", layout="wide")

st.title("🛣️ Nzira: Equity-Weighted Dynamic Road Pricing Simulation")
st.markdown("**Corridor:** Seke Road (Chitungwiza – Harare CBD) | **Framework:** Greenshields & Social-Cost Pricing ($c_{s,t}$)")

st.sidebar.header("⚙️ Policy & Model Parameters")
time_of_day = st.sidebar.slider("Time of Day (Hour)", 5, 21, 7)
lambda_T = st.sidebar.slider("λ_T (Delay Weight)", 0.0, 2.0, 1.0, 0.1)
lambda_H = st.sidebar.slider("λ_H (Health Weight)", 0.0, 2.0, 1.0, 0.1)
lambda_E = st.sidebar.slider("λ_E (Emissions Weight)", 0.0, 2.0, 1.0, 0.1)
vot = st.sidebar.number_input("Value of Time (USD/hr)", 0.5, 15.0, 2.50, 0.25)
corridor_km = 18.5
v_f = 65.0
k_j = 140.0

demand_map = {5:450, 6:1100, 7:1850, 8:1950, 9:1400, 10:1050, 11:1000, 12:1150, 13:1100, 14:1150, 15:1350, 16:1800, 17:2050, 18:1750, 19:1200, 20:750, 21:500}
base_demand = demand_map.get(time_of_day, 1000)

def calc_metrics(d_fac, cap_boost=1.0):
    eff_kj = k_j * cap_boost
    k = min(eff_kj * 0.92, (base_demand * d_fac) / 28.0)
    v = max(8.0, v_f * (1.0 - (k / eff_kj)))
    t_ff = corridor_km / v_f
    t_act = corridor_km / v
    dt = max(0.0, t_act - t_ff)
    ratio = k / eff_kj
    return round(v, 1), round(t_act * 60, 1), round(t_act / t_ff, 2), dt, 0.45 * (ratio ** 1.8), 0.35 * (ratio ** 1.5), round(100 * (0.4 + 0.9 * ratio), 1)

scenarios = (
    ("1. No Pricing (Baseline)", 1.00, 1.00, "none"),
    ("2. Fixed Time-of-Day", 0.91, 1.00, "fixed"),
    ("3. Congestion-Only Dynamic", 0.84, 1.00, "cong"),
    ("4. Nzira + Mobility Credits", 0.81, 1.05, "nzira"),
    ("5. Master Plan: Bus Lanes + Nzira", 0.74, 1.25, "master")
)

peak = set((7, 8, 9, 16, 17, 18))
rows = list()

for name, dfac, cboost, ptype in scenarios:
    spd, tmin, tti, dt, dh, de, pm = calc_metrics(dfac, cboost)
    c_delay = lambda_T * dt * vot
    c_health = lambda_H * dh
    c_emiss = lambda_E * de
    if ptype == "none":
        chg, cred = 0.0, 0.0
    elif ptype == "fixed":
        chg, cred = (1.50 if time_of_day in peak else 0.50), 0.0
    elif ptype == "cong":
        chg, cred = c_delay, 0.0
    elif ptype == "nzira":
        chg = c_delay + c_health + c_emiss
        cred = 0.65 * chg
    else:
        chg = c_delay + c_health + c_emiss
        cred = 0.80 * chg
    rows.append({
        "Scenario": name, "Avg Speed (km/h)": spd, "Travel Time (min)": tmin, "TTI": tti,
        "Private Car Charge ($)": round(chg, 2), "Transit/Active Credit ($)": round(cred, 2),
        "PM2.5 Exposure Index": pm, "Delay ($)": round(c_delay, 2), "Health ($)": round(c_health, 2), "Emissions ($)": round(c_emiss, 2)
    })

df = pd.DataFrame(rows)
base_r = rows.__getitem__(0)
nzira_r = rows.__getitem__(3)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Nzira Speed", f"{nzira_r.get('Avg Speed (km/h)')} km/h", f"+{round(nzira_r.get('Avg Speed (km/h)') - base_r.get('Avg Speed (km/h)'), 1)} km/h")
c2.metric("Travel Time Index", f"{nzira_r.get('TTI')}", f"{round(nzira_r.get('TTI') - base_r.get('TTI'), 2)}", delta_color="inverse")
c3.metric("Dynamic Car Charge", f"${nzira_r.get('Private Car Charge ($)'):.2f}", f"Credit Pool: ${nzira_r.get('Transit/Active Credit ($)'):.2f}")
c4.metric("Roadside PM2.5 Index", f"{nzira_r.get('PM2.5 Exposure Index')}", f"{round(nzira_r.get('PM2.5 Exposure Index') - base_r.get('PM2.5 Exposure Index'), 1)}", delta_color="inverse")

st.divider()
t1, t2, t3, t4 = st.tabs(("📱 Driver & Commuter Phone View", "📊 5-Scenario Comparison", "🧮 Charge Breakdown", "⚖️ Equity Impact"))

with t1:
    st.subheader("Live Smartphone App Preview (What Everyday Users See)")
    role = st.radio("Select User Mode:", ("🚗 Private Car Driver", "🚌 Kombi / Bus Commuter & Walker"), horizontal=True)
    chg_v = nzira_r.get("Private Car Charge ($)")
    cred_v = nzira_r.get("Transit/Active Credit ($)")
    if role.startswith("🚗"):
        off = st.toggle("Simulate Offline Mode (No Mobile Data)", value=True)
        if chg_v >= 0.50:
            st.error(f"🔴 **PEAK RUSH HOUR ({time_of_day:02d}:00) — Rate: ${chg_v:.2f}** | Heavy congestion & fumes near Mbudzi.")
        else:
            st.success(f"🟢 **OFF-PEAK / MODERATE ({time_of_day:02d}:00) — Rate: ${chg_v:.2f}** | Seke Road flowing smoothly.")
        st.info("📡 **Offline Mode:** Virtual Gantry 2 crossed. Fee calculated locally with Anonymous ID `#ZW3829`." if off else "📶 **Online:** Virtual Gantry 2 verified (DOP 1.8) & synced.")
        r1, r2, r3 = st.columns(3)
        r1.metric("Delay Fee", f"${nzira_r.get('Delay ($)'):.2f}")
        r2.metric("Air Quality Fee", f"${nzira_r.get('Health ($)'):.2f}")
        r3.metric("Emissions Fee", f"${nzira_r.get('Emissions ($)'):.2f}")
        st.success(f"💡 **${cred_v:.2f}** of your **${chg_v:.2f}** fee funded EcoCash travel credits for Seke Road kombi/bus riders today.")
    else:
        st.success(f"🎉 **You Earned +${cred_v * 0.5:.2f} in Mobility Credits!**")
        w1, w2 = st.columns(2)
        w1.metric("Weekly Wallet", f"${cred_v * 5:.2f}", "+10 Verified Trips")
        w2.metric("Fare Discount", f"-${cred_v * 0.5:.2f}", "Funded by Peak Car Fees")
        st.info("📲 **Feature Phone?** Dial **`*151*88#`** (USSD) to claim credits to EcoCash, OneMoney, or InnBucks.")

with t2:
    st.dataframe(df.iloc[:, :7], use_container_width=True, hide_index=True)
    st.plotly_chart(px.bar(df, x="Scenario", y="Avg Speed (km/h)", color="Scenario", title="Average Speed by Scenario"), use_container_width=True)
    st.plotly_chart(px.bar(df, x="Scenario", y="PM2.5 Exposure Index", color="Scenario", title="PM2.5 Exposure (Lower is Better)"), use_container_width=True)

with t3:
    fig = go.Figure(data=(
        go.Bar(name="Delay", x=df["Scenario"], y=df["Delay ($)"]),
        go.Bar(name="Health", x=df["Scenario"], y=df["Health ($)"]),
        go.Bar(name="Emissions", x=df["Scenario"], y=df["Emissions ($)"])
    ))
    fig.update_layout(barmode="stack", title="Itemized Charge Breakdown (USD)")
    st.plotly_chart(fig, use_container_width=True)

with t4:
    mc = chg_v * 40
    mcred = cred_v * 40
    eq = pd.DataFrame({
        "Commuter Group": ("Low-Income (Bus/Kombi)", "Low-Income (Walk/Cycle)", "Middle-Income (Car)", "High-Income (Car)"),
        "Monthly Income ($)": (250, 200, 750, 1800),
        "Net Monthly Impact ($)": (round(-mcred * 0.5, 2), round(-mcred * 0.4, 2), round(mc, 2), round(mc, 2))
    })
    eq["% of Income"] = round((eq["Net Monthly Impact ($)"] / eq["Monthly Income ($)"]) * 100, 2)
    st.dataframe(eq, use_container_width=True, hide_index=True)
