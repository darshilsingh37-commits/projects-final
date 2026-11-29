package com.antigravity.devlock;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.KeyEvent;
import android.view.View;
import android.widget.Button;
import android.widget.TextView;
import android.widget.Toast;

public class AuthActivity extends Activity {
    private static final String TARGET_PASSCODE = "226462";
    private final StringBuilder enteredPin = new StringBuilder();
    private TextView tvTitle;
    private TextView tvPinDisplay;
    private TextView tvError;
    private Handler handler = new Handler(Looper.getMainLooper());

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_auth);

        tvTitle = findViewById(R.id.tv_title);
        tvPinDisplay = findViewById(R.id.tv_pin_display);
        tvError = findViewById(R.id.tv_error);

        if (getIntent() != null && getIntent().hasExtra("title")) {
            String title = getIntent().getStringExtra("title");
            if (title != null && !title.isEmpty()) {
                tvTitle.setText(title);
            }
        }

        setupKeypad();
        updatePinDisplay();

        // Default focus on button 1 for seamless D-pad navigation
        View btn1 = findViewById(R.id.btn_1);
        if (btn1 != null) {
            btn1.requestFocus();
        }
    }

    private void setupKeypad() {
        int[] numBtnIds = {
            R.id.btn_0, R.id.btn_1, R.id.btn_2, R.id.btn_3, R.id.btn_4,
            R.id.btn_5, R.id.btn_6, R.id.btn_7, R.id.btn_8, R.id.btn_9
        };

        for (int id : numBtnIds) {
            Button btn = findViewById(id);
            if (btn != null) {
                final String digit = btn.getText().toString();
                btn.setOnClickListener(new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        appendDigit(digit);
                    }
                });
            }
        }

        Button btnClear = findViewById(R.id.btn_clear);
        if (btnClear != null) {
            btnClear.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    clearPin();
                }
            });
        }

        Button btnCancel = findViewById(R.id.btn_cancel);
        if (btnCancel != null) {
            btnCancel.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    cancelAndExit();
                }
            });
        }
    }

    private void appendDigit(String digit) {
        if (enteredPin.length() < 6) {
            enteredPin.append(digit);
            tvError.setText("");
            updatePinDisplay();

            if (enteredPin.length() == 6) {
                verifyPin();
            }
        }
    }

    private void clearPin() {
        enteredPin.setLength(0);
        updatePinDisplay();
    }

    private void updatePinDisplay() {
        StringBuilder sb = new StringBuilder();
        int len = enteredPin.length();
        for (int i = 0; i < 6; i++) {
            if (i < len) {
                sb.append("●  ");
            } else {
                sb.append("○  ");
            }
        }
        tvPinDisplay.setText(sb.toString().trim());
    }

    private void verifyPin() {
        if (enteredPin.toString().equals(TARGET_PASSCODE)) {
            AuthState.setAuthenticated(true);
            Toast.makeText(this, "Security Options Unlocked", Toast.LENGTH_SHORT).show();
            finish();
            overridePendingTransition(0, 0);
        } else {
            tvError.setText("Incorrect Passcode. Try again.");
            handler.postDelayed(new Runnable() {
                @Override
                public void run() {
                    clearPin();
                }
            }, 600);
        }
    }

    private void cancelAndExit() {
        AuthState.setCoolDown(3000);

        try {
            DevLockAccessibilityService service = DevLockAccessibilityService.getInstance();
            if (service != null) {
                service.performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK);
            }
        } catch (Exception ignored) {
        }

        try {
            Intent homeIntent = new Intent(Intent.ACTION_MAIN);
            homeIntent.addCategory(Intent.CATEGORY_HOME);
            homeIntent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(homeIntent);
        } catch (Exception ignored) {
        }

        finish();
        overridePendingTransition(0, 0);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode >= KeyEvent.KEYCODE_0 && keyCode <= KeyEvent.KEYCODE_9) {
            appendDigit(String.valueOf(keyCode - KeyEvent.KEYCODE_0));
            return true;
        }
        if (keyCode >= KeyEvent.KEYCODE_NUMPAD_0 && keyCode <= KeyEvent.KEYCODE_NUMPAD_9) {
            appendDigit(String.valueOf(keyCode - KeyEvent.KEYCODE_NUMPAD_0));
            return true;
        }
        if (keyCode == KeyEvent.KEYCODE_DEL) {
            if (enteredPin.length() > 0) {
                enteredPin.deleteCharAt(enteredPin.length() - 1);
                updatePinDisplay();
            }
            return true;
        }
        if (keyCode == KeyEvent.KEYCODE_BACK) {
            cancelAndExit();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    public void onBackPressed() {
        cancelAndExit();
    }
}
