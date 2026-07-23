#!/usr/bin/env python3
"""
PDF2EPUB Markdown Postprocessor

This script processes markdown content using a set of document-specific fixes
provided in a JSON file. It fixes common error patterns while preserving
markdown formatting and content integrity.

IMPORTANT:
- Do not modify actual content or meaning
- Preserve all markdown formatting
- Validate all regex patterns before replacing
- Use non-destructive transformations only
"""

import re
import argparse
import json
import sys
from pathlib import Path
from typing import List, Tuple, Dict
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MarkdownFix:
    """Represents a specific markdown formatting fix with its regex pattern."""
    def __init__(self, name: str, pattern: str, replacement: str, description: str):
        self.name = name
        self.pattern = pattern
        self.replacement = replacement
        self.description = description
        
    def apply(self, content: str) -> str:
        """Apply the fix while preserving markdown formatting."""
        try:
            # Compile regex pattern
            regex = re.compile(self.pattern, re.MULTILINE | re.DOTALL)
            
            # Count matches before replacement
            matches = len(regex.findall(content))
            
            # Apply fix
            new_content = regex.sub(self.replacement, content)
            
            # Log the changes
            if matches > 0:
                logger.info(f"Applied fix '{self.name}': {matches} matches found and processed")
            
            return new_content
            
        except re.error as e:
            logger.error(f"Regex error in fix '{self.name}': {str(e)}")
            return content
        except Exception as e:
            logger.error(f"Error applying fix '{self.name}': {str(e)}")
            return content

class MarkdownPostprocessor:
    """Handles the postprocessing of markdown files."""
    
    def __init__(self):
        self.fixes: List[MarkdownFix] = []
        
    def add_fix(self, fix: MarkdownFix) -> None:
        """Add a new fix to the processor."""
        self.fixes.append(fix)
        
    def validate_content(self, content: str) -> bool:
        """
        Validate that the content still contains essential markdown elements
        after processing.
        """
        # Check for common markdown structures that should be preserved
        essential_patterns = [
            (r'^#+ .*$', 'headers'),               # Headers
            (r'^\* .*$', 'bullet points'),         # Bullet points
            (r'^\d+\. .*$', 'numbered lists'),     # Numbered lists
            (r'`[^`]+`', 'inline code'),           # Inline code
            (r'^\s*```.*?```', 'code blocks'),     # Code blocks
            (r'!\[.*?\]\(.*?\)', 'images'),        # Images
            (r'\[.*?\]\(.*?\)', 'links'),          # Links
            (r'\*\*.*?\*\*', 'bold text'),         # Bold text
            (r'_.*?_', 'italic text'),             # Italic text
            (r'\|.*?\|', 'tables'),                # Tables
        ]
        
        # Store counts before processing
        initial_counts = {
            name: len(re.findall(pattern, content, re.MULTILINE | re.DOTALL))
            for pattern, name in essential_patterns
        }
        
        return initial_counts
        
    def process_file(self, filepath: Path) -> bool:
        """
        Process a markdown file while preserving its formatting and content.
        Returns True if processing was successful.
        """
        try:
            # Read original content
            original_content = filepath.read_text(encoding='utf-8')
            
            # Validate initial content
            initial_counts = self.validate_content(original_content)
            
            # Create temporary content for processing
            processed_content = original_content
            
            # Apply each fix sequentially
            for fix in self.fixes:
                processed_content = fix.apply(processed_content)
            
            # Validate processed content
            final_counts = self.validate_content(processed_content)
            
            # Compare markdown element counts
            for element, initial_count in initial_counts.items():
                final_count = final_counts[element]
                if final_count < initial_count:
                    logger.warning(
                        f"Warning: Number of {element} decreased from "
                        f"{initial_count} to {final_count}"
                    )
            
            # Write processed content back to the same file
            filepath.write_text(processed_content, encoding='utf-8')
            
            logger.info(f"Successfully processed: {filepath}")
            return True
            
        except Exception as e:
            logger.error(f"Error processing {filepath}: {str(e)}")
            return False

def get_processor_from_json(fixes_json_path: Path) -> MarkdownPostprocessor:
    """
    Load document-specific fixes from a JSON file and return a configured MarkdownPostprocessor.
    """
    processor = MarkdownPostprocessor()
    
    try:
        with open(fixes_json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        patterns = data.get("patterns", [])
        if not patterns:
            logger.warning(f"No patterns found in {fixes_json_path}")

        for p in patterns:
            try:
                fix = MarkdownFix(
                    name=p["pattern_id"],
                    pattern=p["regex"],
                    replacement=p["replacement"],
                    description=p["description"]
                )
                processor.add_fix(fix)
            except KeyError as e:
                logger.error(f"Missing required field {e} in pattern: {p}")

    except Exception as e:
        logger.error(f"Error loading fixes from {fixes_json_path}: {e}")

    return processor

def main():
    parser = argparse.ArgumentParser(description="Postprocess markdown using document-specific fixes.")
    parser.add_argument("input_file", type=Path, help="Path to the markdown file to process.")
    parser.add_argument("--fixes", type=Path, required=True, help="Path to the JSON file containing regex fixes.")

    args = parser.parse_args()
    
    processor = get_processor_from_json(args.fixes)

    if processor.process_file(args.input_file):
        logger.info("Postprocessing completed successfully")
    else:
        logger.error("Postprocessing failed")
        sys.exit(1)

if __name__ == "__main__":
    main()