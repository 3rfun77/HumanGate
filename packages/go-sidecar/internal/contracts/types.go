package contracts

import "time"

type ProjectConfig struct {
	ProjectID      string          `json:"project_id"`
	SiteKey        string          `json:"site_key"`
	Domains        []string        `json:"domains"`
	Actions        []ActionConfig  `json:"actions"`
	RateLimitRules []RateLimitRule `json:"rate_limit_rules"`
	IPRules        []IPRule        `json:"ip_rules"`
}

type ActionConfig struct {
	Name                string          `json:"name"`
	CaptchaType         string          `json:"captcha_type"`
	FallbackCaptchaType string          `json:"fallback_captcha_type"`
	Difficulty          string          `json:"difficulty"`
	TokenTTLSeconds     int             `json:"token_ttl_seconds"`
	RiskThreshold       float64         `json:"risk_threshold"`
	Theme               map[string]any  `json:"theme"`
	RateLimits          []RateLimitRule `json:"rate_limits"`
	IPRules             []IPRule        `json:"ip_rules"`
}

type RateLimitRule struct {
	Scope         string `json:"scope"`
	Algorithm     string `json:"algorithm"`
	Limit         int    `json:"limit"`
	WindowSeconds int    `json:"window_seconds"`
	BurstSize     int    `json:"burst_size"`
}

type IPRule struct {
	CIDR      string     `json:"cidr"`
	Type      string     `json:"type"`
	Mode      string     `json:"mode"`
	Actions   []string   `json:"actions"`
	ExpiresAt *time.Time `json:"expires_at,omitempty"`
}

type TokenPayload struct {
	TokenID      string    `json:"token_id"`
	ProjectID    string    `json:"project_id"`
	SiteKey      string    `json:"site_key"`
	Action       string    `json:"action"`
	Domain       string    `json:"domain"`
	ChallengeID  string    `json:"challenge_id"`
	RemoteIPHash string    `json:"remote_ip_hash"`
	SessionHash  string    `json:"session_hash"`
	IssuedAt     time.Time `json:"issued_at"`
	ExpiresAt    time.Time `json:"expires_at"`
	Nonce        string    `json:"nonce"`
}

type VerifyRequest struct {
	SecretKey      string `json:"secret_key"`
	ResponseToken  string `json:"response_token"`
	RemoteIP       string `json:"remote_ip"`
	ExpectedAction string `json:"expected_action"`
	Domain         string `json:"domain"`
	SessionID      string `json:"session_id"`
	UserAgent      string `json:"user_agent"`
}

type VerifyResponse struct {
	Success       bool           `json:"success"`
	Score         float64        `json:"score"`
	Action        string         `json:"action"`
	Domain        string         `json:"domain"`
	ChallengeType string         `json:"challenge_type"`
	ErrorCodes    []string       `json:"error_codes"`
	Metadata      map[string]any `json:"metadata"`
}
