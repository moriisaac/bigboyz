"""
ML Model inference service
"""
import pandas as pd
import numpy as np
import torch
from pytorch_forecasting import TimeSeriesDataSet, TemporalFusionTransformer
from pytorch_forecasting.metrics import QuantileLoss
from scipy.stats import gaussian_kde
from scipy.signal import argrelextrema
import talib
import os

# Global model cache
_model_cache = {}
_dataset_params_cache = None

def load_model(model_path='cpu_model.pth', params_path='dataset_params.pt'):
    """Load model and dataset parameters (cached)"""
    global _model_cache, _dataset_params_cache
    
    # Resolve paths relative to server directory
    import os
    server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = os.path.join(server_dir, model_path) if not os.path.isabs(model_path) else model_path
    params_path = os.path.join(server_dir, params_path) if not os.path.isabs(params_path) else params_path
    
    cache_key = f"{model_path}_{params_path}"
    if cache_key in _model_cache:
        return _model_cache[cache_key], _dataset_params_cache
    
    # Load dataset parameters
    if _dataset_params_cache is None:
        if not os.path.exists(params_path):
            raise FileNotFoundError(f"Dataset params not found: {params_path}")
        _dataset_params_cache = torch.load(params_path, map_location="cpu", weights_only=False)
    
    # Load model
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model not found: {model_path}. Please copy cpu_model.pth to server directory.")
    
    params = _dataset_params_cache["params"]
    encoders = _dataset_params_cache["encoders"]
    
    init_dataset = TimeSeriesDataSet.from_parameters(
        params,
        pd.DataFrame(),  # Empty for initialization
        categorical_encoders=encoders
    )
    
    tft = TemporalFusionTransformer.from_dataset(
        init_dataset,
        hidden_size=64,
        lstm_layers=3,
        dropout=0.1,
        attention_head_size=4,
        output_size=7,
        loss=QuantileLoss(),
    )
    
    tft.load_state_dict(torch.load(model_path, map_location=torch.device('cpu')))
    tft.eval()
    
    _model_cache[cache_key] = tft
    return tft, _dataset_params_cache

def compute_rsi(df, period=14):
    """Compute RSI indicator"""
    return talib.RSI(df['close'], timeperiod=period)

def compute_custom_rsi_kde(df, rsi_period=14, pivot_len=14, bandwidth=2.71828, steps=100, threshold=0.25):
    """Compute custom RSI-KDE features"""
    df['rsi'] = compute_rsi(df, rsi_period)
    
    # Find pivots
    highs = argrelextrema(df['high'].values, np.greater, order=pivot_len)[0]
    lows = argrelextrema(df['low'].values, np.less, order=pivot_len)[0]
    
    # RSI at pivots
    high_rsi = df['rsi'].iloc[highs].dropna().values
    low_rsi = df['rsi'].iloc[lows].dropna().values
    
    # KDE for high/low pivots
    if len(high_rsi) > 0:
        kde_high = gaussian_kde(high_rsi, bw_method=1/bandwidth)
        x_high = np.linspace(min(high_rsi) - 1, max(high_rsi) + 1, steps)
        y_high = kde_high(x_high)
        max_high_prob = y_high.max()
    else:
        max_high_prob = np.nan
    
    if len(low_rsi) > 0:
        kde_low = gaussian_kde(low_rsi, bw_method=1/bandwidth)
        x_low = np.linspace(min(low_rsi) - 1, max(low_rsi) + 1, steps)
        y_low = kde_low(x_low)
        max_low_prob = y_low.max()
    else:
        max_low_prob = np.nan
    
    # Compute probs for each bar
    df['high_prob'] = np.nan
    df['low_prob'] = np.nan
    
    for i in range(len(df)):
        rsi_val = df['rsi'].iloc[i]
        if not np.isnan(rsi_val):
            if len(high_rsi) > 0:
                nearest_high = np.argmin(np.abs(x_high - rsi_val))
                df.loc[df.index[i], 'high_prob'] = y_high[nearest_high] / max_high_prob if max_high_prob else 0
            if len(low_rsi) > 0:
                nearest_low = np.argmin(np.abs(x_low - rsi_val))
                df.loc[df.index[i], 'low_prob'] = y_low[nearest_low] / max_low_prob if max_low_prob else 0
    
    # Signals
    df['bullish_signal'] = (df['low_prob'] > (1 - threshold)) & (df['low_prob'] > df['high_prob'])
    df['bearish_signal'] = (df['high_prob'] > (1 - threshold)) & (df['high_prob'] > df['low_prob'])
    
    return df

def process_live_data(df, symbol='XAUUSDm'):
    """Process live market data for model inference"""
    df['time_idx'] = range(len(df))
    df['group'] = symbol
    df['chunk_id'] = 'live'
    
    # Technical indicators
    df['ema_fast'] = talib.EMA(df['close'], timeperiod=12)
    df['ema_slow'] = talib.EMA(df['close'], timeperiod=26)
    df['macd'], df['macd_signal'], _ = talib.MACD(df['close'], fastperiod=12, slowperiod=26, signalperiod=9)
    df['atr'] = talib.ATR(df['high'], df['low'], df['close'], timeperiod=14)
    
    # Lags
    for lag in range(1, 6):
        df[f'close_lag{lag}'] = df['close'].shift(lag)
    
    # Custom RSI-KDE
    df = compute_custom_rsi_kde(df)
    df['target_h1'] = 0.0
    
    # Drop NaNs
    df = df.dropna()
    return df

def parse_predict_output(tft, dataloader, df):
    """Parse model prediction output"""
    raw_output = tft.predict(dataloader, mode='quantiles', return_index=True)
    predictions = None
    index = None
    
    if not isinstance(raw_output, tuple):
        predictions = raw_output
    else:
        for item in raw_output:
            if isinstance(item, torch.Tensor) or (isinstance(item, np.ndarray) and item.ndim >= 2):
                predictions = item
            elif isinstance(item, pd.DataFrame) and 'time_idx' in item.columns:
                index = item
        if predictions is None and len(raw_output) > 0:
            predictions = raw_output[0]
        if index is None and len(raw_output) > 1:
            if isinstance(raw_output[-1], pd.DataFrame):
                index = raw_output[-1]
    
    if predictions is None:
        raise ValueError("Could not identify predictions in output")
    
    if isinstance(predictions, torch.Tensor):
        predictions = predictions.cpu().numpy()
    
    if index is None:
        num_preds = predictions.shape[0] if hasattr(predictions, 'shape') else len(predictions)
        index = pd.DataFrame({'time_idx': df['time_idx'].tail(num_preds).values})
    
    return predictions, index

def predict(df, model_path='cpu_model.pth', params_path='dataset_params.pt'):
    """
    Generate prediction from market data
    
    Args:
        df: DataFrame with OHLCV data (columns: open, high, low, close, volume)
        model_path: Path to model file
        params_path: Path to dataset params file
    
    Returns:
        dict with prediction results
    """
    # Load model
    tft, obj = load_model(model_path, params_path)
    
    # Process data
    processed_df = process_live_data(df.copy())
    
    if len(processed_df) == 0:
        raise ValueError("No valid data after processing")
    
    # Create dataset
    dataset = TimeSeriesDataSet.from_parameters(
        obj["params"],
        processed_df,
        categorical_encoders=obj["encoders"],
        predict=True
    )
    
    # Create dataloader
    dataloader = dataset.to_dataloader(train=False, batch_size=1, num_workers=0)
    
    # Predict
    predictions, index = parse_predict_output(tft, dataloader, processed_df)
    
    # Get last prediction
    last_pred = predictions[-1]
    median_return = float(last_pred[:, 3].mean().item())
    
    # Get last row features
    last_row = processed_df.iloc[-1]
    
    return {
        'median_return': median_return,
        'bullish_signal': bool(last_row['bullish_signal']),
        'bearish_signal': bool(last_row['bearish_signal']),
        'rsi': float(last_row['rsi']) if 'rsi' in last_row else None,
        'high_prob': float(last_row['high_prob']) if 'high_prob' in last_row else None,
        'low_prob': float(last_row['low_prob']) if 'low_prob' in last_row else None
    }





