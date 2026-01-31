"""
Stateless trading engine - determines trading actions based on predictions
"""
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from server.services.model_service import predict

def calculate_roc(recent_medians, window_size, normal_roc_sensitivity):
    """Calculate Rate of Change from recent median returns"""
    if len(recent_medians) < window_size:
        return None
    
    window = np.array(recent_medians[-window_size:])
    
    # Split: past and recent groups
    past_group = window[:window_size - 1]
    recent_group = window[1:]
    
    # EWMA for recency (alpha=0.4)
    alpha = 0.4
    ewma_past = pd.Series(past_group).ewm(alpha=alpha).mean().iloc[-1]
    ewma_recent = pd.Series(recent_group).ewm(alpha=alpha).mean().iloc[-1]
    
    delta = ewma_recent - ewma_past
    sigma = np.std(window)
    
    if sigma > 1e-6:
        roc = (delta / sigma) * normal_roc_sensitivity
    else:
        roc = delta * normal_roc_sensitivity / 1e-6
    
    return float(roc)

def determine_trading_action(
    median_return,
    bullish_signal,
    bearish_signal,
    open_trades_count,
    config,
    recent_predictions=None,
    session_state=None
):
    """
    Determine trading action based on prediction and config
    
    Args:
        median_return: Predicted median return
        bullish_signal: Bullish signal flag
        bearish_signal: Bearish signal flag
        open_trades_count: Current number of open trades
        config: TradingConfig object
        recent_predictions: List of recent prediction dicts for ROC calculation
        session_state: Current session state (flip_consecutive, pause_flips)
    
    Returns:
        dict with action details
    """
    if session_state is None:
        session_state = {
            'flip_consecutive': 0,
            'pause_flips': False
        }
    
    flip_consecutive = session_state.get('flip_consecutive', 0)
    pause_flips = session_state.get('pause_flips', False)
    
    # Check max open trades
    if open_trades_count >= config.max_open_trades:
        return {
            'action': None,
            'flipped': False,
            'reason': f'Max open trades ({config.max_open_trades}) reached',
            'flip_consecutive': flip_consecutive,
            'pause_flips': pause_flips
        }
    
    # Calculate ROC if we have history
    roc = None
    if recent_predictions and len(recent_predictions) >= (config.roc_window - 1):
        recent_medians = [p.get('median_return', 0) for p in recent_predictions[-(config.roc_window - 1):]] + [median_return]
        if len(recent_medians) >= config.roc_window:
            roc = calculate_roc(recent_medians, config.roc_window, config.normal_roc_sensitivity)
    
    # Range thresholds
    abs_median = abs(median_return)
    normal_range = config.normal_low_threshold <= abs_median <= config.normal_high_threshold
    flip_range = config.flip_low_threshold <= abs_median <= config.flip_high_threshold
    abs_roc = abs(roc) if roc is not None else 0.0
    
    action = None
    flipped = False
    static_action = None
    is_flip_range_trade = False
    
    # Static checks first (ranges)
    if normal_range:
        # Normal: gate by ROC
        if abs_roc <= config.normal_roc_sensitivity:
            static_action = "BUY" if median_return > 0 else "SELL"
        else:
            # Flip and place
            static_action = "SELL" if median_return > 0 else "BUY"
            flipped = True
    elif flip_range and not pause_flips:
        # Flip: no ROC gate
        static_action = "SELL" if median_return > 0 else "BUY"
        flipped = True
        is_flip_range_trade = True
    
    # ROC independent trigger if no static
    if static_action is None and roc is not None and abs_roc > config.roc_trade_sensitivity:
        action = "SELL" if roc > 0 else "BUY"
        flipped = True
    else:
        action = static_action
    
    # Update flip counters
    if action and is_flip_range_trade:
        flip_consecutive += 1
        if flip_consecutive >= config.flip_max_consecutive:
            pause_flips = True
    elif action:
        # Normal or ROC: reset
        pause_flips = False
        flip_consecutive = 0
    
    return {
        'action': action,
        'flipped': flipped,
        'roc': roc if roc is not None else 0.0,
        'flip_consecutive': flip_consecutive,
        'pause_flips': pause_flips,
        'is_flip_range_trade': is_flip_range_trade
    }

def process_trading_cycle(
    market_data_df,
    config,
    recent_predictions=None,
    session_state=None,
    model_path='cpu_model.pth',
    params_path='dataset_params.pt'
):
    """
    Process a complete trading cycle:
    1. Generate prediction from market data
    2. Determine trading action
    3. Return decision
    
    Args:
        market_data_df: DataFrame with OHLCV data
        config: TradingConfig object
        recent_predictions: Recent predictions for ROC
        session_state: Current session state
        model_path: Path to model file
        params_path: Path to dataset params
    
    Returns:
        dict with prediction and action details
    """
    # Generate prediction
    prediction_result = predict(market_data_df, model_path, params_path)
    
    # Get open trades count (this would come from agent)
    # For now, we'll need to get it from the agent or database
    open_trades_count = 0  # This should be fetched from agent/db
    
    # Determine action
    action_result = determine_trading_action(
        median_return=prediction_result['median_return'],
        bullish_signal=prediction_result['bullish_signal'],
        bearish_signal=prediction_result['bearish_signal'],
        open_trades_count=open_trades_count,
        config=config,
        recent_predictions=recent_predictions,
        session_state=session_state
    )
    
    # Combine results
    timestamp = datetime.now(timezone.utc)
    
    return {
        'timestamp': timestamp,
        'median_return': prediction_result['median_return'],
        'bullish_signal': prediction_result['bullish_signal'],
        'bearish_signal': prediction_result['bearish_signal'],
        'action': action_result['action'],
        'flipped': action_result['flipped'],
        'roc': action_result['roc'],
        'flip_consecutive': action_result['flip_consecutive'],
        'pause_flips': action_result['pause_flips'],
        'open_trades': open_trades_count,
        'rsi': prediction_result.get('rsi'),
        'high_prob': prediction_result.get('high_prob'),
        'low_prob': prediction_result.get('low_prob')
    }





