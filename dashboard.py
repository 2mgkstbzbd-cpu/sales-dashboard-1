import streamlit as st
import pandas as pd
import plotly.express as px
import os

# -----------------------------------------------------------------------------
# 1. Page Config
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="经销商数据分析看板",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------------------------------------------
# 2. Custom CSS
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', 'Microsoft YaHei', sans-serif;
    }
    
    .stApp {
        background-color: #F5F7FA;
    }
    
    /* Metrics */
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        padding: 20px;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        border: 1px solid #E1E4E8;
    }
    
    /* Headers */
    h1, h2, h3 {
        color: #1F2937;
    }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        border-radius: 4px 4px 0 0;
        gap: 1px;
        padding-top: 10px;
        padding-bottom: 10px;
    }
    
    /* Expander */
    .streamlit-expanderHeader {
        background-color: #FFFFFF;
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 3. Data Logic
# -----------------------------------------------------------------------------

@st.cache_data
def load_data(uploaded_file):
    """
    Load and process data from uploaded file (CSV or Excel).
    """
    try:
        if uploaded_file.name.endswith('.csv'):
            try:
                df = pd.read_csv(uploaded_file, encoding='gbk')
            except:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, encoding='gb18030')
        else:
            df = pd.read_excel(uploaded_file)
            
        # Basic Cleaning
        # Ensure column names are clean
        df.columns = [str(c).strip() for c in df.columns]
        
        # Identify Month Columns (Assume '1月', '2月', etc. or columns 4 onwards if strict structure)
        # Based on user requirement: Col 1-3 are dimensions, 4+ are months.
        # Let's try to detect "X月" pattern first, fallback to index.
        month_cols = [c for c in df.columns if '月' in c and c not in ['品牌省区名称', '经销商名称', '门店名称']]
        
        # If headers are standard: 品牌省区名称, 经销商名称, 门店名称
        # Normalize dimension columns
        rename_map = {}
        if '品牌省区名称' in df.columns: rename_map['品牌省区名称'] = '省区'
        if '经销商名称' not in df.columns and len(df.columns) > 1: rename_map[df.columns[1]] = '经销商名称'
        if '门店名称' not in df.columns and len(df.columns) > 2: rename_map[df.columns[2]] = '门店名称'
        
        df = df.rename(columns=rename_map)
        
        # Validate critical columns
        required = ['省区', '经销商名称', '门店名称']
        for req in required:
            if req not in df.columns:
                # Fallback: Assume positional 0, 1, 2
                if len(df.columns) >= 3:
                    df.columns.values[0] = '省区'
                    df.columns.values[1] = '经销商名称'
                    df.columns.values[2] = '门店名称'
                else:
                    st.error(f"数据格式错误：缺失列 {req}")
                    return None

        # Re-identify month cols after rename
        month_cols = [c for c in df.columns if c not in required]
        
        # Ensure numeric
        for col in month_cols:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
        # --- Core Metric Calculation ---
        # 1. Total Shipment
        df['总出库数'] = df[month_cols].sum(axis=1)
        
        # 2. Effective Months (Count where Shipment > 0)
        # Using gt(0).sum() to strictly follow requirement
        df['有效月份数'] = df[month_cols].gt(0).sum(axis=1)
        
        # 3. Avg Monthly Shipment
        df['平均每月出库数'] = df.apply(
            lambda r: r['总出库数'] / r['有效月份数'] if r['有效月份数'] > 0 else 0, 
            axis=1
        ).round(1)
        
        # Classification
        def classify(x):
            if x >= 4: return 'A类门店 (>=4)'
            elif 2 <= x < 4: return 'B类门店 (2-4)'
            elif 1 <= x < 2: return 'C类门店 (1-2)'
            else: return 'D类门店 (<1)'
            
        df['门店分类'] = df['平均每月出库数'].apply(classify)
        
        return df, month_cols
        
    except Exception as e:
        st.error(f"数据加载失败: {str(e)}")
        return None, None

# -----------------------------------------------------------------------------
# 4. Sidebar & Layout
# -----------------------------------------------------------------------------

st.sidebar.title("🛠️ 数据控制台")

# File Uploader
uploaded_file = st.sidebar.file_uploader("上传数据表 (Excel/CSV)", type=['xlsx', 'xls', 'csv'])

# Default file logic for demo
DEFAULT_FILE = r'c:\Users\lkcat\Desktop\新建文件夹(8\import.csv'
file_to_load = None

if uploaded_file:
    file_to_load = uploaded_file
elif os.path.exists(DEFAULT_FILE):
    st.sidebar.info("使用默认演示数据")
    # We need to open it as a file object for consistency if using read_csv with encoding options
    # But load_data handles file object or path logic differently in pandas usually. 
    # Let's adjust load_data to handle path if needed or just pass object.
    # For simplicity, let's wrap default file in logic or just pass path if not uploaded.
    # But st.file_uploader returns a BytesIO. 
    # Let's just pass the path string to load_data if it's a string.
    pass 

# Main Logic
if uploaded_file or os.path.exists(DEFAULT_FILE):
    # Load
    if uploaded_file:
        df_raw, month_cols = load_data(uploaded_file)
    else:
        # Hack to create a file-like object or just modify load_data to accept path
        # Let's modify load_data slightly to be robust
        class FileWrapper:
            def __init__(self, path): self.path = path
            @property
            def name(self): return self.path
        
        # Actually pandas read_csv accepts path. 
        # I'll create a separate quick loader for the default path to avoid complexity
        try:
            df_raw = pd.read_csv(DEFAULT_FILE, encoding='gbk')
            # Same processing... duplicate code warning. 
            # Let's just use the logic from load_data but adapted.
            # Rerunning load_data logic here for path:
            df_raw.columns = [str(c).strip() for c in df_raw.columns]
            rename_map = {}
            if '品牌省区名称' in df_raw.columns: rename_map['品牌省区名称'] = '省区'
            if len(df_raw.columns) > 1: rename_map[df_raw.columns[1]] = '经销商名称'
            if len(df_raw.columns) > 2: rename_map[df_raw.columns[2]] = '门店名称'
            df_raw = df_raw.rename(columns=rename_map)
            month_cols = [c for c in df_raw.columns if '月' in c]
            for c in month_cols: df_raw[c] = pd.to_numeric(df_raw[c], errors='coerce').fillna(0)
            df_raw['总出库数'] = df_raw[month_cols].sum(axis=1)
            df_raw['有效月份数'] = df_raw[month_cols].gt(0).sum(axis=1)
            df_raw['平均每月出库数'] = df_raw.apply(lambda r: r['总出库数']/r['有效月份数'] if r['有效月份数']>0 else 0, axis=1).round(0).astype(int)
            def classify(x):
                if x >= 4: return 'A类门店 (>=4)'
                elif 2 <= x < 4: return 'B类门店 (2-4)'
                elif 1 <= x < 2: return 'C类门店 (1-2)'
                else: return 'D类门店 (<1)'
            df_raw['门店分类'] = df_raw['平均每月出库数'].apply(classify)
            
            # Ensure integer for display
            df_raw['总出库数'] = df_raw['总出库数'].astype(int)
            for col in month_cols:
                df_raw[col] = df_raw[col].astype(int)
        except Exception as e:
            st.error(f"默认文件加载失败: {e}")
            df_raw = None

    if df_raw is not None:
        # --- Filters ---
        st.sidebar.markdown("---")
        st.sidebar.subheader("筛选条件")
        
        # Province Filter
        provinces = ['全部'] + sorted(list(df_raw['省区'].unique()))
        sel_prov = st.sidebar.selectbox("选择省区", provinces)
        
        # Distributor Filter
        if sel_prov != '全部':
            dist_options = ['全部'] + sorted(list(df_raw[df_raw['省区']==sel_prov]['经销商名称'].unique()))
        else:
            dist_options = ['全部'] + sorted(list(df_raw['经销商名称'].unique()))
        sel_dist = st.sidebar.selectbox("选择经销商", dist_options)
        
        # Apply Filters
        df = df_raw.copy()
        if sel_prov != '全部':
            df = df[df['省区'] == sel_prov]
        if sel_dist != '全部':
            df = df[df['经销商名称'] == sel_dist]
            
        # Analysis Button
        if st.sidebar.button("开始分析 🚀", type="primary"):
            st.session_state['run_analysis'] = True
            
        # Display Network URL in Sidebar
        try:
            ip = get_host_ip()
            url = f"http://{ip}:8501"
            st.sidebar.markdown("---")
            st.sidebar.success(f"📡 **共享链接 (局域网)**:\n\n[{url}]({url})")
            st.sidebar.caption("⚠️ 仅供同一Wi-Fi/内网下的同事访问")
            
            # External Sharing Guide
            with st.sidebar.expander("🌐 如何让外网用户访问?"):
                st.markdown("""
                **方案一：内网穿透 (推荐临时使用)**
                1. 下载工具: [Cpolar](https://www.cpolar.com/) 或 [Ngrok](https://ngrok.com/)
                2. 安装并运行工具
                3. 输入命令映射端口:
                   ```bash
                   cpolar http 8501
                   ```
                4. 复制生成的公网链接发给对方
                
                **方案二：云端部署 (推荐长期使用)**
                1. 将代码上传至 GitHub
                2. 访问 [Streamlit Cloud](https://streamlit.io/cloud)
                3. 连接 GitHub 仓库即可一键发布
                """)
        except:
            pass
            
        if st.session_state.get('run_analysis', True): # Default True for instant preview
            
            # --- Header ---
            st.title("📈 经销商出库数据分析看板")
            st.markdown(f"当前数据范围: **{sel_prov}** / **{sel_dist}** | 包含 **{len(df)}** 家门店")
            
            # --- Tabs ---
            tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 核心概览", "🏆 榜单排名", "📈 ABCD效能分析", "📝 数据明细", "🔍 查询分析"])
            
            # === TAB 1: OVERVIEW ===
            with tab1:
                # KPIs
                c1, c2, c3, c4 = st.columns(4)
                c1.metric("门店总数", f"{len(df)}")
                c2.metric("总出库量", f"{df['总出库数'].sum():,.0f}")
                c3.metric("店均月出库", f"{int(df['总出库数'].mean()):d}")
                c4.metric("有效活跃门店", f"{len(df[df['总出库数'] > 0])}")
                
                st.markdown("---")
                
                # Trend Chart (Moved from Tab 2)
                st.subheader("📅 月度出库趋势分析")
                
                if month_cols:
                    trend_df = df.melt(id_vars=['省区', '经销商名称'], value_vars=month_cols, var_name='月份', value_name='出库数')
                    # Convert '1月' to numeric 1 for sorting
                    trend_df['Month_Num'] = trend_df['月份'].str.extract('(\d+)').astype(int)
                    trend_df = trend_df.sort_values('Month_Num')
                    
                    # Aggregate
                    trend_agg = trend_df.groupby(['Month_Num', '月份'])['出库数'].sum().reset_index()
                    
                    fig_line = px.line(trend_agg, x='月份', y='出库数', markers=True, text='出库数',
                                      title='整体月度出库趋势', template='plotly_white')
                    fig_line.update_traces(line_color='#1890FF', line_width=3, hovertemplate='%{y:.0f}', textposition="top center")
                    fig_line.update_layout(yaxis=dict(tickformat=",d"))
                    st.plotly_chart(fig_line, use_container_width=True)
                    
                    # Trend by Province (if Multiple)
                    if len(df['省区'].unique()) > 1:
                        with st.expander("查看各省区趋势对比", expanded=True):
                            trend_prov = trend_df.groupby(['Month_Num', '月份', '省区'])['出库数'].sum().reset_index()
                            
                            # Create Chart
                            fig_line_prov = px.line(trend_prov, x='月份', y='出库数', color='省区', markers=True)
                            
                            # 2. Line Width & Hover
                            fig_line_prov.update_traces(line=dict(width=3), hovertemplate='%{y:.0f}')
                            
                            # 3. Add End Labels (Annotations)
                            # Get last point for each province
                            last_points = trend_prov.sort_values('Month_Num').groupby('省区').last().reset_index()
                            
                            annotations = []
                            for _, row in last_points.iterrows():
                                annotations.append(dict(
                                    xref='x', yref='y',
                                    x=row['月份'], y=row['出库数'],
                                    text=f"<b>{row['省区']}</b>",
                                    showarrow=False,
                                    xanchor='left', yanchor='middle',
                                    font=dict(size=14, color='black'),
                                    bgcolor="rgba(255,255,255,0.7)", # Add background for readability
                                    xshift=10
                                ))
                            
                            fig_line_prov.update_layout(annotations=annotations)
                            
                            # 5-7. Layout Optimization
                            fig_line_prov.update_layout(
                                height=800, # 1. Double Height
                                xaxis=dict(
                                    showgrid=True, gridcolor='#E0E0E0', # 7. Grid
                                    title_font=dict(size=14),
                                    tickfont=dict(size=12)
                                ),
                                yaxis=dict(
                                    showgrid=True, gridcolor='#E0E0E0', 
                                    tickformat=",d",
                                    title="出库数量",
                                    title_font=dict(size=14),
                                    tickfont=dict(size=12)
                                ),
                                legend=dict(
                                    title_font=dict(size=14),
                                    font=dict(size=12),
                                    yanchor="top", y=0.99, xanchor="left", x=1.02 # Move legend out a bit
                                ),
                                margin=dict(r=100), # Add right margin for labels
                                font=dict(family="Microsoft YaHei"), # Ensure font supports Chinese
                                template='plotly_white'
                            )
                            
                            st.plotly_chart(fig_line_prov, use_container_width=True)
                            
                    # Trend by Distributor (If Single Province selected)
                    elif len(df['经销商名称'].unique()) > 1:
                        with st.expander("查看各经销商趋势对比", expanded=True):
                            trend_dist = trend_df.groupby(['Month_Num', '月份', '经销商名称'])['出库数'].sum().reset_index()
                            
                            # Create Chart
                            fig_line_dist = px.line(trend_dist, x='月份', y='出库数', color='经销商名称', markers=True)
                            
                            # Styling (Match Province Chart)
                            fig_line_dist.update_traces(line=dict(width=3), hovertemplate='月份: %{x}<br>出库数: %{y:.0f}')
                            
                            # Annotations for End Labels
                            last_points_d = trend_dist.sort_values('Month_Num').groupby('经销商名称').last().reset_index()
                            
                            annotations_d = []
                            for _, row in last_points_d.iterrows():
                                annotations_d.append(dict(
                                    xref='x', yref='y',
                                    x=row['月份'], y=row['出库数'],
                                    text=f"<b>{row['经销商名称']}</b>",
                                    showarrow=False,
                                    xanchor='left', yanchor='middle',
                                    font=dict(size=14, color='black'),
                                    bgcolor="rgba(255,255,255,0.7)",
                                    xshift=10
                                ))
                            fig_line_dist.update_layout(annotations=annotations_d)
                            
                            fig_line_dist.update_layout(
                                height=800,
                                xaxis=dict(showgrid=True, gridcolor='#E0E0E0', title_font=dict(size=14), tickfont=dict(size=12)),
                                yaxis=dict(showgrid=True, gridcolor='#E0E0E0', tickformat=",d", title="出库数量", title_font=dict(size=14), tickfont=dict(size=12)),
                                legend=dict(title_font=dict(size=14), font=dict(size=12), yanchor="top", y=0.99, xanchor="left", x=1.02),
                                margin=dict(r=150), # More margin for potentially longer distributor names
                                font=dict(family="Microsoft YaHei"),
                                template='plotly_white'
                            )
                            st.plotly_chart(fig_line_dist, use_container_width=True)
                            
                else:
                    st.warning("未检测到月份数据，无法生成趋势图")

            # === TAB 2: RANKINGS ===
            with tab2:
                c_rank1, c_rank2 = st.columns(2)
                
                with c_rank1:
                    st.subheader("🏆 TOP 10 经销商")
                    dist_rank = df.groupby('经销商名称')['总出库数'].sum().sort_values(ascending=True).tail(10)
                    fig_dist = px.bar(dist_rank, x='总出库数', y=dist_rank.index, orientation='h', text='总出库数',
                                     title="经销商出库排行 (前10)", color_discrete_sequence=['#722ED1'])
                    fig_dist.update_traces(texttemplate='%{text:.0f}', hovertemplate='经销商: %{y}<br>总出库数: %{x:.0f}')
                    fig_dist.update_layout(yaxis_title="", xaxis=dict(tickformat=",d"))
                    st.plotly_chart(fig_dist, use_container_width=True)
                    
                with c_rank2:
                    st.subheader("🏪 TOP 10 门店")
                    store_rank = df.nlargest(10, '总出库数')[['门店名称', '总出库数', '省区']]
                    fig_store = px.bar(store_rank, x='总出库数', y='门店名称', orientation='h', text='总出库数',
                                      title="门店出库排行 (前10)", color='省区')
                    fig_store.update_traces(texttemplate='%{text:.0f}', hovertemplate='门店: %{y}<br>总出库数: %{x:.0f}')
                    fig_store.update_layout(yaxis_title="", yaxis={'categoryorder':'total ascending'}, xaxis=dict(tickformat=",d"))
                    st.plotly_chart(fig_store, use_container_width=True)
                    
                st.subheader("🌍 省区排名")
                prov_rank = df.groupby('省区')['总出库数'].sum().sort_values(ascending=False).reset_index()
                # Convert floats to ints for display
                prov_rank['总出库数'] = prov_rank['总出库数'].astype(int)
                st.dataframe(prov_rank, use_container_width=True)

            # === TAB 3: ABCD ANALYSIS ===
            with tab3:
                st.subheader("📊 Q3 vs Q4 门店效能对比分析")
                
                # Check for Q3/Q4 columns
                q3_cols = [c for c in month_cols if c in ['7月', '8月', '9月']]
                q4_cols = [c for c in month_cols if c in ['10月', '11月', '12月']]
                
                if not q3_cols or not q4_cols:
                    st.warning("⚠️ 数据源缺失7-12月的完整数据，无法进行Q3 vs Q4对比分析")
                else:
                    # Logic
                    # Calculate Q3 Class
                    df['Q3_Sum'] = df[q3_cols].sum(axis=1)
                    df['Q3_Avg'] = df['Q3_Sum'] / 3
                    
                    # Calculate Q4 Class
                    df['Q4_Sum'] = df[q4_cols].sum(axis=1)
                    df['Q4_Avg'] = df['Q4_Sum'] / 3
                    
                    def classify_score(x):
                        if x >= 4: return 'A'
                        elif 2 <= x < 4: return 'B'
                        elif 1 <= x < 2: return 'C'
                        else: return 'D'
                        
                    df['Class_Q3'] = df['Q3_Avg'].apply(classify_score)
                    df['Class_Q4'] = df['Q4_Avg'].apply(classify_score)
                    
                    # Comparison Metrics
                    q3_counts = df['Class_Q3'].value_counts().sort_index()
                    q4_counts = df['Class_Q4'].value_counts().sort_index()
                    
                    # Overview Cards
                    c1, c2, c3, c4 = st.columns(4)
                    
                    def render_metric(col, cls_label):
                        curr = q4_counts.get(cls_label, 0)
                        prev = q3_counts.get(cls_label, 0)
                        delta = curr - prev
                        col.metric(f"{cls_label}类门店 (Q4)", f"{curr:.0f}", f"{delta:.0f} (环比)")
                        
                    render_metric(c1, 'A')
                    render_metric(c2, 'B')
                    render_metric(c3, 'C')
                    render_metric(c4, 'D')
                    
                    st.markdown("---")
                    
                    # Province Comparison Chart
                    st.subheader("🗺️ 各省区ABCD类门店数量对比 (Q3 vs Q4)")
                    
                    # Prepare Data for Chart
                    # Group by Province and Class for Q3
                    prov_q3 = df.groupby(['省区', 'Class_Q3']).size().reset_index(name='Count')
                    prov_q3['Period'] = 'Q3'
                    prov_q3.rename(columns={'Class_Q3': 'Class'}, inplace=True)
                    
                    # Group by Province and Class for Q4
                    prov_q4 = df.groupby(['省区', 'Class_Q4']).size().reset_index(name='Count')
                    prov_q4['Period'] = 'Q4'
                    prov_q4.rename(columns={'Class_Q4': 'Class'}, inplace=True)
                    
                    # Combine
                    prov_comp = pd.concat([prov_q3, prov_q4])
                    
                    # Interactive Selection
                    sel_period = st.radio("选择展示周期:", ["Q4 (本期)", "Q3 (上期)"], horizontal=True)
                    target_period = 'Q4' if 'Q4' in sel_period else 'Q3'
                    
                    chart_data = prov_comp[prov_comp['Period'] == target_period]
                    
                    fig_bar_prov_class = px.bar(chart_data, x='省区', y='Count', color='Class',
                                               title=f"各省区门店等级分布 ({target_period})",
                                               category_orders={"Class": ["A", "B", "C", "D"]},
                                               color_discrete_map={'A':'#52C41A', 'B':'#1890FF', 'C':'#FAAD14', 'D':'#FF4D4F'},
                                               text='Count')
                    fig_bar_prov_class.update_traces(textposition='inside', texttemplate='%{text:.0f}', hovertemplate='省区: %{x}<br>数量: %{y:.0f}')
                    fig_bar_prov_class.update_layout(yaxis_title="门店数量", xaxis_title="省区", yaxis=dict(tickformat=",d"))
                    st.plotly_chart(fig_bar_prov_class, use_container_width=True)
                    
                    st.markdown("---")
                    
                    # Migration Matrix
                    st.subheader("🔄 门店等级变动明细")
                    
                    # Define Change Type
                    def get_change_type(row):
                        order = {'A': 4, 'B': 3, 'C': 2, 'D': 1}
                        score_q3 = order[row['Class_Q3']]
                        score_q4 = order[row['Class_Q4']]
                        
                        if score_q3 == score_q4: return '持平'
                        elif score_q4 > score_q3: return '升级 ⬆️'
                        else: return '降级 ⬇️'
                        
                    df['变动类型'] = df.apply(get_change_type, axis=1)
                    
                    # Summary of Changes
                    change_counts = df['变动类型'].value_counts()
                    st.info(f"📊 变动概览: 升级 {change_counts.get('升级 ⬆️', 0):.0f} 家 | 降级 {change_counts.get('降级 ⬇️', 0):.0f} 家 | 持平 {change_counts.get('持平', 0):.0f} 家")
                    
                    # Detailed Table
                    # Filters
                    c_f1, c_f2 = st.columns(2)
                    filter_prov = c_f1.selectbox("筛选省区", ['全部'] + list(df['省区'].unique()), key='abcd_prov')
                    filter_change = c_f2.selectbox("筛选变动类型", ['全部', '升级 ⬆️', '降级 ⬇️', '持平'], key='abcd_change')
                    
                    view_df = df.copy()
                    if filter_prov != '全部':
                        view_df = view_df[view_df['省区'] == filter_prov]
                    if filter_change != '全部':
                        view_df = view_df[view_df['变动类型'] == filter_change]
                    
                    # Round Avg columns for display
                    view_df['Q3_Avg'] = view_df['Q3_Avg'].round(1) # Keep 1 decimal for avg score or 0? User said "ALL data no decimal". Let's do 0 or 1?
                    # "≥4 is A". If 3.9 appears as 4, it's confusing. But user said "No decimal".
                    # Let's follow instruction strictly: round(0) for display.
                    view_df['Q3_Avg'] = view_df['Q3_Avg'].round(0).astype(int)
                    view_df['Q4_Avg'] = view_df['Q4_Avg'].round(0).astype(int)
                        
                    st.dataframe(
                        view_df[['省区', '经销商名称', '门店名称', 'Class_Q3', 'Class_Q4', '变动类型', 'Q3_Avg', 'Q4_Avg']],
                        use_container_width=True
                    )

            # === TAB 4: DETAILS ===
            with tab4:
                st.subheader("📋 数据明细表")
                
                with st.expander("ℹ️ 查看计算逻辑说明"):
                    st.markdown("""
                    ### 核心指标计算公式
                    1. **总出库数**: 该门店所有月份入库件数之和。
                    2. **有效月份数**: 入库件数大于0的月份数量 (不包含0或空值的月份)。
                    3. **平均每月出库数**: 
                       $$ \\text{平均每月出库数} = \\frac{\\text{总出库数}}{\\text{有效月份数}} $$
                       *(结果四舍五入取整)*
                    """)
                
                # Filter Columns
                display_cols = ['省区', '经销商名称', '门店名称', '总出库数', '有效月份数', '平均每月出库数', '门店分类'] + month_cols
                st.dataframe(df[display_cols], use_container_width=True)
                
                # Download
                csv = df[display_cols].to_csv(index=False).encode('utf-8-sig')
                st.download_button(
                    label="📥 下载分析结果 (CSV)",
                    data=csv,
                    file_name='门店数据分析结果.csv',
                    mime='text/csv',
                )

            # === TAB 5: SEARCH & ANALYSIS ===
            with tab5:
                st.subheader("🔍 多维度查询分析")
                
                # Create 3 sub-tabs for different dimensions
                search_t1, search_t2, search_t3 = st.tabs(["🏙️ 按省区查询", "🏢 按经销商查询", "🏪 按门店查询"])
                
                # --- Sub-Tab 1: Province Dimension ---
                with search_t1:
                    c1, c2 = st.columns([3, 1])
                    prov_input = c1.text_input("输入省区名称", placeholder="如：北京 / 广东...").strip()
                    prov_btn = c2.button("查询省区", type="primary", key="btn_prov")
                    
                    if 'prov_active' not in st.session_state: st.session_state.prov_active = False
                    if prov_btn: st.session_state.prov_active = True
                    
                    if st.session_state.prov_active and prov_input:
                        # Filter Provinces
                        matched_provs = df[df['省区'].astype(str).str.contains(prov_input, case=False, na=False)]['省区'].unique()
                        
                        if len(matched_provs) > 0:
                            st.success(f"找到 {len(matched_provs)} 个匹配省区")
                            selected_prov = st.selectbox("请选择省区查看合计趋势:", matched_provs, key="sel_prov")
                            
                            # Aggregate Data for Province
                            prov_data = df[df['省区'] == selected_prov]
                            
                            st.markdown(f"### 📊 {selected_prov} - 全省合计趋势")
                            st.caption(f"包含经销商数: {prov_data['经销商名称'].nunique()} | 门店总数: {len(prov_data)}")
                            
                            if month_cols:
                                # Sum monthly columns
                                prov_trend = pd.DataFrame({
                                    '月份': month_cols,
                                    '出库数': prov_data[month_cols].sum().values
                                })
                                prov_trend['Month_Num'] = prov_trend['月份'].str.extract('(\d+)').astype(int)
                                prov_trend = prov_trend.sort_values('Month_Num')
                                
                                fig_p = px.line(prov_trend, x='月份', y='出库数', markers=True, text='出库数', 
                                              title=f"{selected_prov} - 月度总出库趋势")
                                fig_p.update_traces(line_color='#1890FF', line_width=3, hovertemplate='月份: %{x}<br>合计出库: %{y:.0f}', textposition="top center")
                                fig_p.update_layout(yaxis=dict(tickformat=",d"))
                                st.plotly_chart(fig_p, use_container_width=True)
                                
                                st.dataframe(prov_trend.T, use_container_width=True)
                        else:
                            st.warning("未找到匹配的省区")
                    elif st.session_state.prov_active:
                         st.warning("请输入省区关键词")

                # --- Sub-Tab 2: Distributor Dimension ---
                with search_t2:
                    c1, c2 = st.columns([3, 1])
                    dist_input = c1.text_input("输入经销商名称", placeholder="如：张三商贸...").strip()
                    dist_btn = c2.button("查询经销商", type="primary", key="btn_dist")
                    
                    if 'dist_active' not in st.session_state: st.session_state.dist_active = False
                    if dist_btn: st.session_state.dist_active = True
                    
                    if st.session_state.dist_active and dist_input:
                        matched_dists = df[df['经销商名称'].astype(str).str.contains(dist_input, case=False, na=False)]['经销商名称'].unique()
                        
                        if len(matched_dists) > 0:
                            st.success(f"找到 {len(matched_dists)} 个匹配经销商")
                            selected_dist = st.selectbox("请选择经销商查看合计趋势:", matched_dists, key="sel_dist")
                            
                            # Aggregate Data for Distributor
                            dist_data = df[df['经销商名称'] == selected_dist]
                            
                            st.markdown(f"### 📊 {selected_dist} - 经销商合计趋势")
                            st.caption(f"覆盖省区: {', '.join(dist_data['省区'].unique())} | 门店总数: {len(dist_data)}")
                            
                            if month_cols:
                                dist_trend = pd.DataFrame({
                                    '月份': month_cols,
                                    '出库数': dist_data[month_cols].sum().values
                                })
                                dist_trend['Month_Num'] = dist_trend['月份'].str.extract('(\d+)').astype(int)
                                dist_trend = dist_trend.sort_values('Month_Num')
                                
                                fig_d = px.line(dist_trend, x='月份', y='出库数', markers=True, text='出库数',
                                              title=f"{selected_dist} - 月度总出库趋势")
                                fig_d.update_traces(line_color='#FAAD14', line_width=3, hovertemplate='月份: %{x}<br>合计出库: %{y:.0f}', textposition="top center")
                                fig_d.update_layout(yaxis=dict(tickformat=",d"))
                                st.plotly_chart(fig_d, use_container_width=True)
                                
                                st.dataframe(dist_trend.T, use_container_width=True)
                        else:
                            st.warning("未找到匹配的经销商")
                    elif st.session_state.dist_active:
                         st.warning("请输入经销商关键词")

                # --- Sub-Tab 3: Store Dimension (Original Logic) ---
                with search_t3:
                    c1, c2 = st.columns([3, 1])
                    store_input = c1.text_input("输入门店名称", placeholder="如：爱婴岛...").strip()
                    store_btn = c2.button("查询门店", type="primary", key="btn_store")
                    
                    if 'store_active' not in st.session_state: st.session_state.store_active = False
                    if store_btn: st.session_state.store_active = True
                    
                    if st.session_state.store_active and store_input:
                        mask = df['门店名称'].astype(str).str.contains(store_input, case=False, na=False)
                        matched_stores = df[mask]
                        
                        if not matched_stores.empty:
                            st.success(f"找到 {len(matched_stores)} 个匹配门店")
                            
                            # Display List
                            st.dataframe(matched_stores[['省区', '经销商名称', '门店名称']], use_container_width=True, hide_index=True)
                            
                            # Select for Detail
                            matched_stores['select_label'] = matched_stores.apply(
                                lambda x: f"{x['门店名称']} ({x['经销商名称']})", axis=1
                            )
                            selected_store_label = st.selectbox("请选择门店查看详情:", matched_stores['select_label'], key="sel_store")
                            
                            selected_row = matched_stores[matched_stores['select_label'] == selected_store_label].iloc[0]
                            
                            st.markdown("---")
                            st.markdown(f"### 📈 {selected_row['门店名称']} - 门店趋势")
                            
                            if month_cols:
                                row_trend = pd.DataFrame({
                                    '月份': month_cols,
                                    '出库数': [selected_row[c] for c in month_cols]
                                })
                                row_trend['Month_Num'] = row_trend['月份'].str.extract('(\d+)').astype(int)
                                row_trend = row_trend.sort_values('Month_Num')
                                
                                fig_s = px.line(row_trend, x='月份', y='出库数', markers=True, text='出库数',
                                              title=f"{selected_row['门店名称']} - 月度出库趋势")
                                fig_s.update_traces(line_color='#722ED1', line_width=3, hovertemplate='月份: %{x}<br>出库数: %{y:.0f}', textposition="top center")
                                fig_s.update_layout(yaxis=dict(tickformat=",d"))
                                st.plotly_chart(fig_s, use_container_width=True)
                        else:
                            st.warning("未找到匹配的门店")
                    elif st.session_state.store_active:
                         st.warning("请输入门店关键词")

else:
    st.info("请在左侧上传数据文件以开始分析。")
