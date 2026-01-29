import streamlit as st
import sqlite3
import pandas as pd
import plotly.express as px
from datetime import date

# --- Database Configuration ---
DB_NAME = "workout_data.db"

def init_db():
    """Initializes the SQLite database and creates the workouts table if it doesn't exist."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            exercise TEXT NOT NULL,
            weight REAL,
            reps INTEGER,
            sets INTEGER,
            notes TEXT
        )
    ''')
    conn.commit()
    conn.close()

def add_workout(date_val, exercise, weight, reps, sets, notes):
    """Adds a new workout record to the database."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''
        INSERT INTO workouts (date, exercise, weight, reps, sets, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (date_val, exercise, weight, reps, sets, notes))
    conn.commit()
    conn.close()

def get_workouts(limit=10):
    """Retrieves the most recent workouts."""
    conn = sqlite3.connect(DB_NAME)
    # Using Pandas directly for easier display
    query = "SELECT * FROM workouts ORDER BY date DESC, id DESC LIMIT ?"
    df = pd.read_sql_query(query, conn, params=(limit,))
    conn.close()
    return df

def get_exercise_data(exercise_name):
    """Retrieves all data for a specific exercise for visualization."""
    conn = sqlite3.connect(DB_NAME)
    query = "SELECT * FROM workouts WHERE exercise = ? ORDER BY date ASC"
    df = pd.read_sql_query(query, conn, params=(exercise_name,))
    conn.close()
    return df

def get_unique_exercises():
    """Retrieves a list of unique exercise names from the database."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT DISTINCT exercise FROM workouts ORDER BY exercise ASC")
    exercises = [row[0] for row in c.fetchall()]
    conn.close()
    return exercises

# --- App Configuration ---
st.set_page_config(page_title="健身追蹤器", page_icon="💪", layout="wide")

# Initialize DB
init_db()

# --- Application Layout ---
st.title("💪 個人健身追蹤器")

# Sidebar for Navigation
page = st.sidebar.radio("導航", ["記錄訓練", "數據分析"])

if page == "記錄訓練":
    st.header("📝 記錄新訓練")
    
    with st.form("workout_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        
        with col1:
            date_input = st.date_input("日期", date.today())
            
            # Smart exercise selection: Dropdown + "Add New" option logic
            existing_exercises = get_unique_exercises()
            # Combine common defaults if DB is empty
            if not existing_exercises:
                existing_exercises = ["臥推 (Bench Press)", "深蹲 (Squat)", "硬舉 (Deadlift)", "肩推 (Overhead Press)"]
            
            exercise_option = st.selectbox(
                "選擇動作", 
                options=["請選擇或輸入..."] + existing_exercises + ["新增動作..."]
            )
            
            # If user wants to add new, show text input. Otherwise use selected.
            new_exercise_name = ""
            exercise_final = ""
            
            if exercise_option == "新增動作...":
                new_exercise_name = st.text_input("輸入新動作名稱")
                exercise_final = new_exercise_name
            elif exercise_option == "請選擇或輸入...":
                 # Fallback/Empty state
                 exercise_final = ""
            else:
                exercise_final = exercise_option

        with col2:
            weight_input = st.number_input("重量 (kg)", min_value=0.0, step=0.5)
            reps_input = st.number_input("次數 (Reps)", min_value=0, step=1)
            sets_input = st.number_input("組數 (Sets)", min_value=0, step=1)
        
        notes_input = st.text_area("筆記", placeholder="今天感覺狀況不錯...")
        
        submitted = st.form_submit_button("儲存紀錄")
        
        if submitted:
            if not exercise_final:
                st.error("請選擇或輸入一個動作名稱。")
            else:
                add_workout(date_input, exercise_final, weight_input, reps_input, sets_input, notes_input)
                st.success(f"已新增 {exercise_final} 到您的日誌！")

    st.markdown("---")
    st.header("🕒 近期紀錄")
    recent_df = get_workouts(10)
    
    if not recent_df.empty:
        # Calculate Volume for display
        recent_df['volume'] = recent_df['weight'] * recent_df['reps'] * recent_df['sets']
        # Translate column names for display
        display_df = recent_df.rename(columns={
            'date': '日期',
            'exercise': '動作',
            'weight': '重量',
            'reps': '次數',
            'sets': '組數',
            'notes': '筆記',
            'volume': '總量'
        })
        st.dataframe(display_df, use_container_width=True)
    else:
        st.info("尚未有訓練紀錄。開始訓練吧！ 🏋️")

elif page == "數據分析":
    st.header("📈 進度分析")
    
    exercises = get_unique_exercises()
    
    if not exercises:
        st.warning("無資料。請先記錄一些訓練！")
    else:
        selected_exercise = st.selectbox("選擇要分析的動作", exercises)
        
        if selected_exercise:
            df = get_exercise_data(selected_exercise)
            
            if not df.empty:
                # Calculate Volume
                df['volume'] = df['weight'] * df['reps'] * df['sets']
                
                # Tabbed view for different metrics
                tab1, tab2 = st.tabs(["最大重量 (Max Weight)", "訓練總量 (Volume)"])
                
                with tab1:
                    st.subheader(f"最大重量進展: {selected_exercise}")
                    # Usually max weight per day. Group by date to find max if multiple entries exist.
                    daily_max = df.groupby('date')['weight'].max().reset_index()
                    
                    fig_weight = px.line(
                        daily_max, 
                        x='date', 
                        y='weight', 
                        markers=True,
                        title=f"{selected_exercise} - 最大重量趨勢",
                        labels={'weight': '重量 (kg)', 'date': '日期'}
                    )
                    st.plotly_chart(fig_weight, use_container_width=True)
                    
                with tab2:
                    st.subheader(f"訓練總量進展: {selected_exercise}")
                    # Sum volume per day? Or Max volume set? 
                    # Usually total volume per session is a good metric.
                    # Since our DB entries are per "log" (set or exercise session), let's sum by date.
                    daily_vol = df.groupby('date')['volume'].sum().reset_index()
                    
                    fig_vol = px.line(
                        daily_vol, 
                        x='date', 
                        y='volume', 
                        markers=True,
                        title=f"{selected_exercise} - 訓練總量 (重量 x 次數 x 組數) 趨勢",
                        labels={'volume': '總量 (kg)', 'date': '日期'}
                    )
                    st.plotly_chart(fig_vol, use_container_width=True)
            else:
                st.info("此動作尚無資料。")
