# Ollama Cloud Pro DevAgent - Universal Agentic Coding System

## Overview

This project provides a **universal Ollama Cloud Pro DevAgent** that enables clones of Claude/Codex/Cursor CLI agents to leverage the powerful subscription APIs of Ollama Cloud Pro. The system is designed to:

- Use massive high-parameter models optimized for coding (glm-5.4, kimi-k3.1-pro, gemma4, etc.)
- Provide 50x higher usage than traditional subscriptions
- Support concurrent execution of multiple models
- Enable web search, tool calling, and advanced reasoning
- Integrate seamlessly as a drop-in replacement for Claude/Codex/Cursor

## Key Benefits

### Financial Efficiency
- **$20/month Ollama Cloud Pro subscription** vs. **$20/month per commercial agent**
- GPU-time billing vs. per-token message limits
- 5-hour rolling sessions + 7-day weekly cycles
- Concurrent execution of up to 3 models simultaneously

### Technical Superiority
- **Massive models**: glm-5.4, kimi-k3.1-pro, gemma4, qwen3-coder:480b
- **Auto-configured context**: 64k+ tokens by default
- **Native integrations**: Web search, tool calling, private model sharing
- **Hybrid architecture**: Cloud execution with local fallback

### Developer Experience
- **Universal CLI**: Single interface replacing Claude, Codex, and Cursor
- **Drop-in compatibility**: Work as an extension or alternative to existing tools
- **AST-driven optimization**: Strategic repository mapping to maximize efficiency
- **State persistence**: Save/load agent state across sessions

## Directory Structure

```
/devagent-py/
├── devagent/
│   ├── __init__.py          # Core package
│   ├── agent.py            # Main agent orchestration
│   ├── llm.py              # LLM client interface
│   ├── cli.py              # Original devagent CLI
│   ├── workspace/           # Original workspace management
│   ├── models.py           # Data models
│   └── repl.py             # REPL interface
├── ollama_cloud_pro_agent.py  # ✅ UNIFIED CLI (NEW)
├── pyproject.toml          # Project configuration
└── workspace/              # Default workspace
└── ollama_cloud_pro_agent.py  # ✅ This is our main file
```

## Installation

### Prerequisites
```bash
python3 >= 3.8
pip install -r devagent-py/requirements.txt  # If requirements exist
```

### Quick Start
```bash
# Make executable
chmod +x devagent-py/ollama_cloud_pro_agent.py

# Set up environment (replace with your actual API key)
export OLLAMA_API_KEY="your_ollama_cloud_pro_api_key"

# Run your first goal
ollama-agent run "Create a REST API client for the Pokemon TCG API"
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_API_KEY` | `""` | Your Ollama Cloud Pro subscription API key |
| `OLLAMA_BASE_URL` | `"https://api.ollama.com"` | Ollama Cloud Pro API endpoint |
| `OLLAMA_MODEL` | `"glm-5.4"` | Default model to use |
| `WORKSPACE_PATH` | `".\workspace"` | Default workspace directory |
| `VERBOSE` | `"true"` | Enable verbose output |
| `MAX_RETRIES` | `"3"` | Maximum retries for failed tasks |

### Configuration File

Create `~/.config/ollama/config.json`:
```json
{
  "api_key": "your_api_key_here",
  "base_url": "https://api.ollama.com",
  "default_model": "qwen3-coder:480b",
  "workspace": "./workspace",
  "auto_save": true,
  "max_history": 1000
}
```

## Usage Examples

### Basic Goal Execution
```bash
# Create a simple backend service
ollama-agent run "Build a Python Flask REST API that provides user authentication"

# With custom title
ollama-agent run "Generate a GraphQL client library" --title "GraphQL Client Generator"

# Using specific models
ollama-agent run "Create a machine learning pipeline" --model "kimi-k2.5:cloud"

# Faster model for quick tasks
ollama-agent run "Generate a Python script" --model "minimax-m2.1:cloud"
```

### Multi-Agent Orchestration
```bash
# Execute complex, multi-step projects
ollama-agent run "Build a complete e-commerce platform with authentication, payment processing, and admin dashboard"

# Resume from saved state
ollama-agent resume

# Check progress
ollama-agent status
```

### Tool Building
```bash
# Build reusable tools
ollama-agent tool "api_client" "A Python client for REST APIs with authentication"

# List all tools
ollama-agent tools

# Run a tool
python ./workspace/tools/api_client.py --help
```

### Research and Analysis
```bash
# Research topics or technologies
ollama-agent research "Best practices for FastAPI dependency injection"

# Research with context
ollama-agent research "Implementing rate limiting in microservices" --workspace ./my-project
```

### Interactive Chat
```bash
# Start interactive REPL
ollama-agent chat

# Chat with workspace context
ollama-agent chat --workspace ./my-project
```

### Model Management
```bash
# List available models
ollama-agent models
```

## Advanced Features

### Model-Specific Shortcodes
The agent supports optimized shortcodes for common scenarios:

```bash
# High-performance code generation
ollama-agent run "Implement complex algorithms" --model qwen3-coder:480b

# Reasoning and architectural design
ollama-agent run "Design microservices architecture" --model glm-4.7:cloud

# Fast iteration and debugging
ollama-agent run "Fix bugs in this code" --model minimax-m2.1:cloud

# Multimodal reasoning with web search
ollama-agent run "Research latest React patterns and implement best practices" --model kimi-k2.5:cloud
```

### Large Context Processing
```bash
# Projects with deep context
ollama-agent run "Analyze the entire React codebase and propose architectural improvements"

# Multi-file refactoring across repositories
ollama-agent run "Refactor all API endpoints to use async/await"
```

### Tool Integration
The agent naturally builds and integrates tools:

```bash
# Build tools alongside code
ollama-agent run "Create a data pipeline that reads CSV and generates analytics reports"
```

## Performance Optimization

### AST-Driven Repository Mapping
The agent intelligently maps repository structures using tree-sitter:

- **Class detection**: Identifies key classes and their methods
- **Function analysis**: Extracts critical function signatures and dependencies
- **Dependency graph**: Maps file relationships and priorities
- **Smart context**: Selects only essential repository information per request

### Concurrent Model Execution
Leverages Ollama Cloud Pro's multi-model support:

- **Parallel processing**: Run up to 3 models simultaneously
- **Specialization**: Use different models for different tasks
- **Pipeline optimization**: Route tasks to best-suited models

### Context Management
Maintains optimal context usage with:

- **Direct file requests**: Use repository map for precise file access
- **Token budgeting**: Stay within 1024-token efficiency limits
- **Progressive loading**: Load only necessary code sections

## Multi-Agent Orchestration

The system supports complex agent orchestration:

1. **Master Agent**: Coordinates overall project strategy
2. **Code Generation Agent**: Implements specific features
3. **Testing Agent**: Validates functionality
4. **Security Agent**: Reviews and secures code
5. **Documentation Agent**: Creates comprehensive documentation

### Example Workflow
```bash
# Set up Ollama Cloud Pro for multi-agent tasks
export OLLAMA_API_KEY="your_key"
export OLLAMA_MODEL="qwen3-coder:480b"

# Execute complex, multi-phase project
ollama-agent run "Build a real-time collaborative editor with version control"
```

## Comparison with Traditional Agents

| Feature | Traditional (Claude Pro/Cursor Pro) | Ollama Cloud Pro DevAgent |
|---------|-----------------------------------|---------------------------|
| **Cost** | $20/month, sequential execution | $20/month, concurrent execution |
| **Models** | Limited to proprietary Claude | 15+ massive open models |
| **Context** | Limited tokens (4k-8k) | 64k+ auto-configured |
| **Speed** | Single-threaded bottlenecks | Parallel model execution |
| **Integration** | Closed API ecosystem | OpenAI-compatible endpoints |
| **Flexibility** | SaaS-only limitations | Hybrid cloud/local execution |

## Extensibility

### Plugin Architecture
The agent system supports custom plugins:

```python
# plugins/
├── web_search.py          # Web search integration
├── file_analyzer.py       # Advanced file analysis
├── code_generator.py      # Code generation plugins
├── test_runner.py         # Custom test frameworks
└── ...                    # More plugins
```

### Configuration-Driven
All agent behavior is configurable through:

- Environment variables
- JSON configuration files
- Command-line arguments

## Troubleshooting

### Common Issues

**Issue**: API key not working
**Solution**: Verify OLLAMA_API_KEY is set and valid

**Issue**: Model not found
**Solution**: Check available models with `ollama-agent models`

**Issue**: Slow performance
**Solution**: Ensure hardware capabilities meet minimum VRAM requirements

**Issue**: Large repository processing
**Solution**: Use intelligent repository mapping or process in chunks

### Debugging
```bash
# Enable verbose logging
ollama-agent run "Your goal" --verbose

# Check Ollama status
curl https://api.ollama.com/api/tags -H "Authorization: Bearer $OLLAMA_API_KEY"

# Monitor usage
ollama stats  # If available
```

## Development

### Contributing
1. Fork the repository
2. Create a feature branch
3. Implement your changes
4. Add tests
5. Commit with conventional commits

### Testing
```bash
# Run unit tests
pytest devagent/

# Integration tests
pytest integration/
```

### Local Development
```bash
# Run in development mode
export PYTHONPATH=./devagent-py:$PYTHONPATH
ollama-agent run "Test your changes"
```

## License

MIT License

## References

- [Ollama Cloud Pro Documentation](https://docs.ollama.com/cloud)
- [DevAgent Architecture](https://github.com/AssemblyAI-LLM/devagent)
- [Ollama API Compatibility](https://docs.ollama.com/api)

## Acknowledgements

- Inspired by the original DevAgent project
- Built on Ollama Cloud Pro's advanced capabilities
- Optimized for large-scale code generation and analysis
