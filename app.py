from dataclasses import asdict
from pathlib import Path
import json,pandas as pd,streamlit as st
from src.geocode import geocode_address
from src.tnm import LidarProduct,download_product,search_lidar_products
from src.lidar_processing import process_lidar
from src.visualization import point_cloud_figure
st.set_page_config(page_title="Solar Site LiDAR POC",layout="wide")
st.title("Solar Site LiDAR Proof of Concept")
st.caption("Address or coordinates → USGS 3DEP availability → LAZ crop → ground-normalized tree-height preview")
for k,v in {"latitude":None,"longitude":None,"matched_address":"","products":[],"search_debug":{},"downloaded_path":"","processed":None}.items():
    if k not in st.session_state: st.session_state[k]=v
t1,t2,t3,t4=st.tabs(["1. Site","2. USGS products","3. Process point cloud","4. Build notes"])
with t1:
    address=st.text_input("U.S. project address",value="416 Mudcreek Rd, Lamoine, ME 04605")
    a,b=st.columns(2)
    if a.button("Geocode address",type="primary",use_container_width=True):
        try:
            with st.spinner("Contacting Census Geocoder..."): r=geocode_address(address)
            st.session_state.latitude=r.latitude;st.session_state.longitude=r.longitude;st.session_state.matched_address=r.matched_address;st.success(f"Matched: {r.matched_address}")
        except Exception as e: st.error(str(e))
    if b.button("Use plan coordinates",use_container_width=True): st.session_state.latitude=44.511703;st.session_state.longitude=-68.324078;st.success("Loaded sample-plan coordinates.")
    c,d=st.columns(2); lat=c.number_input("Latitude",value=float(st.session_state.latitude or 44.511703),format="%.7f"); lon=d.number_input("Longitude",value=float(st.session_state.longitude or -68.324078),format="%.7f"); st.session_state.latitude=lat;st.session_state.longitude=lon
    radius=st.slider("LiDAR search radius",100,1000,250,50)
    if st.button("Check USGS 3DEP LiDAR availability",type="primary"):
        try:
            with st.spinner("Searching The National Map..."): p,dbg=search_lidar_products(lat,lon,float(radius))
            st.session_state.products = [asdict(x) for x in p]
st.session_state.search_debug = dbg

if p:
    st.success(f"Found {len(p)} product(s).")
else:
    st.warning("No LAS/LAZ products returned. See diagnostics.")
        except Exception as e: st.error(f"USGS search failed: {e}")
with t2:
    pdicts=st.session_state.products
    if not pdicts: st.info("Run availability check first.")
    else:
        products=[LidarProduct(**x) for x in pdicts]; st.dataframe(pd.DataFrame([p.display_dict() for p in products]),use_container_width=True,hide_index=True); idx=st.selectbox("Product to download",range(len(products)),format_func=lambda i:products[i].title); sel=products[idx]; st.code(sel.download_url); st.warning("USGS source tiles may be large; this POC downloads a tile and crops locally.")
        if st.button("Download selected LAZ/LAS",type="primary"):
            try:
                with st.spinner("Downloading..."): path=download_product(sel,Path("data/downloads"))
                st.session_state.downloaded_path=str(path);st.success(f"Downloaded: {path}")
            except Exception as e: st.error(f"Download failed: {e}")
    with st.expander("TNM API diagnostics"): st.json(st.session_state.search_debug)
with t3:
    up=st.file_uploader("Or upload an existing LAS/LAZ",type=["las","laz"]); lidar_path=None
    if up:
        p=Path("data/downloads")/up.name;p.write_bytes(up.getvalue());lidar_path=p
    elif st.session_state.downloaded_path: lidar_path=Path(st.session_state.downloaded_path)
    if lidar_path: st.write(f"**Selected file:** `{lidar_path}`")
    crop=st.slider("Property processing radius",40,200,100,10); maxp=st.select_slider("Maximum retained points",options=[100000,250000,500000,800000,1200000],value=500000)
    if st.button("Process property point cloud",type="primary",disabled=lidar_path is None):
        try:
            with st.spinner("Cropping and calculating heights..."): result=process_lidar(lidar_path,float(st.session_state.latitude),float(st.session_state.longitude),float(crop),int(maxp))
            st.session_state.processed=result;st.success("Processed.")
        except Exception as e: st.error(str(e))
    r=st.session_state.processed
    if r is not None:
        m1,m2,m3,m4=st.columns(4);m1.metric("Points",f"{r.metadata['points_in_crop']:,}");m2.metric("Ground",f"{r.metadata['ground_points']:,}");m3.metric("Vegetation",f"{r.metadata['vegetation_points']:,}");m4.metric("99.5% height",f"{r.metadata['max_height_agl_m']*3.28084:.1f} ft")
        l,rr=st.columns(2);l.pyplot(point_cloud_figure(r,False));rr.pyplot(point_cloud_figure(r,True));st.json({**r.metadata,"crs":r.crs_text,"address_point_in_lidar_crs":r.center_xy})
        export={"latitude":st.session_state.latitude,"longitude":st.session_state.longitude,"source":"USGS 3DEP / uploaded LAS-LAZ","metadata":r.metadata,"crs":r.crs_text};st.download_button("Download site metadata JSON",json.dumps(export,indent=2),"lidar_site_metadata.json","application/json")
with t4:
    st.write("This milestone proves geocoding, USGS availability search, LAS/LAZ download or upload, property cropping, ground normalization, and vegetation visualization. The next milestone adds click-to-place manual tree markers with LiDAR-assisted height and canopy measurements.")
