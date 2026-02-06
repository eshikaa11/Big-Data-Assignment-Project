# TfL Bus Travel Time Prediction Project 🚌

## Overview
This project focuses on Big Data analytics and Machine Learning using **Apache Spark (PySpark)** to predict bus travel times between stops for Transport for London (TfL) services. The project utilizes a Random Forest Regression model to estimate journey durations based on distance, route position, and other locality features.

The analysis is performed on real-world data from Metroline services (Routes 81, 107, 292, etc.), processing thousands of journey segments to build a robust predictive system.

## 📂 Project Structure

| File | Description |
|------|-------------|
| `analysis.ipynb` | **Main Project Notebook**. Contains the complete pipeline: Data Loading, EDA, Cleaning, Feature Engineering, Model Training (Random Forest), Evaluation, and the Interactive Prediction System. |
| `xml_to_csv_comprehensive_extractor.py` | Python script to extract structured data from raw `TransXChange` XML files into a CSV format for analysis. |
| `tfl_bus_data_comprehensive.csv` | The processed dataset containing bus route, stop, and timing information used for training the model. |
| `ML_PREDICTION_OPPORTUNITIES.md` | Documentation outlining potential machine learning tasks and feature descriptions found in the dataset. |
| `Metroline_TfL_9w6A35W/` | Directory containing the raw source XML data files. |

## 🛠️ Technologies Used
- **Python**: Core programming language.
- **PySpark**: For big data processing, dataframes, and machine learning (MLlib).
- **Pandas**: For lightweight data manipulation and visualization integration.
- **Matplotlib & Seaborn**: For data visualization (histograms, scatter plots, heatmaps).

## 📊 Project Workflow

### 1. Data Ingestion & Exploration
*   Loads data into a PySpark DataFrame.
*   Analyzes schema, statistics, and distributions of key variables (`RunTime_minutes`, `Distance_meters`).

### 2. Data Cleaning
*   **Null Handling**: Removes records with missing critical information.
*   **Outlier Removal**: Uses IQR method to filter out unrealistic travel times.
*   **Validation**: Ensures logical sequences (ToSequence > FromSequence) and valid distances.

### 3. Feature Engineering
*   **Categorical Indexing**: Converts string columns (`LineName`, `Direction`, `Locality`) into numerical indices.
*   **Derived Features**: Calculates speed (km/h), categorizes segment lengths (Short/Medium/Long), and determines route position (Beginning/Middle/End).
*   **Vector Assembly**: Combines all features into a single vector for the ML model.

### 4. Machine Learning Model
*   **Algorithm**: Random Forest Regressor.
*   **Split**: 80% Training, 20% Testing.
*   **Metrics**: Evaluated using RMSE (Root Mean Squared Error), MAE (Mean Absolute Error), and R² (Variance Explained).

### 5. Interactive Prediction
*   The final section of the notebook includes an interactive tool where users can:
    1.  Select a Bus Route.
    2.  Choose Direction (Inbound/Outbound).
    3.  Pick Start and End stops.
    4.  See the **Predicted Travel Time** vs. Actual Time.

## 🚀 How to Run

1.  **Prerequisites**: Ensure Python and Java (for Spark) are installed.
    ```bash
    pip install pyspark pandas matplotlib seaborn
    ```
2.  **Generate Data** (Optional if CSV exists):
    Run the extraction script to source data from XMLs.
    ```bash
    python xml_to_csv_comprehensive_extractor.py
    ```
3.  **Run Analysis**:
    Open `analysis.ipynb` in VS Code or Jupyter Notebook. Execute cells sequentially to:
    - Process the data.
    - Train the model.
    - View visualizations.
    - Use the interactive predictor at the bottom.

## 📈 Key Findings
*   **Distance** is the strongest predictor of travel time.
*   The model achieves high accuracy (R² > 0.85) for most routes.
*   Traffic and locality changes introduce variance that the model captures through categorical features.

---
*Created by eshikaa11*
