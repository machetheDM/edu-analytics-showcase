"""
EduAnalytics CAPS/Umalusi Calculation Engine
============================================
Handles:
- CAPS level calculation (1-7) from percentage marks
- APS calculation (best 6 subjects, excluding Life Orientation)
- Symbol determination (A-G, *)
- Result determination (Pass/Fail)
"""
from typing import List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class Level(Enum):
    """CAPS Levels 1-7"""
    LEVEL_1 = 1  # 0-29%
    LEVEL_2 = 2  # 30-39%
    LEVEL_3 = 3  # 40-49%
    LEVEL_4 = 4  # 50-59%
    LEVEL_5 = 5  # 60-69%
    LEVEL_6 = 6  # 70-79%
    LEVEL_7 = 7  # 80-100%


class Symbol(Enum):
    """Umalusi Admission Symbols"""
    A = "A"  # 80-100%
    B = "B"  # 70-79%
    C = "C"  # 60-69%
    D = "D"  # 50-59%
    E = "E"  # 40-49%
    F = "F"  # 30-39%
    G = "G"  # 0-29%
    STAR = "*"  # Special case


@dataclass
class SubjectMark:
    """Represents a subject mark with metadata"""
    subject_code: str
    subject_name: str
    mark_value: int
    level: Level
    points: int
    exclude_from_aps: bool = False
    is_core: bool = False


@dataclass
class LearnerResult:
    """Complete learner calculation results"""
    learner_id: int
    surname: str
    grade: str
    subject_marks: List[SubjectMark]
    total_marks: int
    average_percentage: float
    aps_score: int
    symbol: Symbol
    result: str  # Pass/Fail
    bachelor_pass: bool
    diploma_pass: bool
    certificate_pass: bool


class CAPSCalculator:
    """CAPS/Umalusi calculation engine"""
    
    # CAPS Level boundaries
    LEVEL_BOUNDARIES = [
        (80, 100, Level.LEVEL_7),
        (70, 79, Level.LEVEL_6),
        (60, 69, Level.LEVEL_5),
        (50, 59, Level.LEVEL_4),
        (40, 49, Level.LEVEL_3),
        (30, 39, Level.LEVEL_2),
        (0, 29, Level.LEVEL_1),
    ]
    
    # APS Points per level
    APS_POINTS = {
        Level.LEVEL_7: 7,
        Level.LEVEL_6: 6,
        Level.LEVEL_5: 5,
        Level.LEVEL_4: 4,
        Level.LEVEL_3: 3,
        Level.LEVEL_2: 2,
        Level.LEVEL_1: 1,
    }
    
    # Symbol boundaries
    SYMBOL_BOUNDARIES = [
        (80, 100, Symbol.A),
        (70, 79, Symbol.B),
        (60, 69, Symbol.C),
        (50, 59, Symbol.D),
        (40, 49, Symbol.E),
        (30, 39, Symbol.F),
        (0, 29, Symbol.G),
    ]
    
    @classmethod
    def calculate_level(cls, mark: int) -> Level:
        """Calculate CAPS level from percentage mark"""
        for min_mark, max_mark, level in cls.LEVEL_BOUNDARIES:
            if min_mark <= mark <= max_mark:
                return level
        return Level.LEVEL_1
    
    @classmethod
    def calculate_points(cls, mark: int) -> int:
        """Calculate APS points from percentage mark"""
        level = cls.calculate_level(mark)
        return cls.APS_POINTS[level]
    
    @classmethod
    def calculate_symbol(cls, average_percentage: float) -> Symbol:
        """Calculate symbol from average percentage"""
        for min_mark, max_mark, symbol in cls.SYMBOL_BOUNDARIES:
            if min_mark <= average_percentage <= max_mark:
                return symbol
        return Symbol.G
    
    @classmethod
    def calculate_aps(cls, subject_marks: List[SubjectMark]) -> int:
        """Calculate APS score (best 6 subjects, excluding Life Orientation)"""
        # Filter out subjects excluded from APS (like Life Orientation)
        eligible_marks = [
            mark for mark in subject_marks 
            if not mark.exclude_from_aps and mark.mark_value is not None
        ]
        
        # Sort by mark value (descending) to get best subjects
        eligible_marks.sort(key=lambda x: x.mark_value, reverse=True)
        
        # Take best 6 subjects
        best_6 = eligible_marks[:6]
        
        # Sum APS points
        aps_score = sum(mark.points for mark in best_6)
        return aps_score
    
    @classmethod
    def calculate_total_and_average(cls, subject_marks: List[SubjectMark]) -> Tuple[int, float]:
        """Calculate total marks and average percentage"""
        valid_marks = [
            mark.mark_value for mark in subject_marks 
            if mark.mark_value is not None
        ]
        
        if not valid_marks:
            return 0, 0.0
        
        total = sum(valid_marks)
        average = total / len(valid_marks)
        return total, average
    
    @classmethod
    def determine_pass_status(cls, aps_score: int, subject_marks: List[SubjectMark]) -> Tuple[str, bool, bool, bool]:
        """Determine pass status based on APS and subject requirements"""
        # Check for failed subjects (below 30%)
        failed_subjects = [
            mark for mark in subject_marks 
            if mark.mark_value is not None and mark.mark_value < 30
        ]
        
        # Count core subjects passed
        core_passed = [
            mark for mark in subject_marks 
            if mark.is_core and mark.mark_value is not None and mark.mark_value >= 30
        ]
        
        # Basic pass requirements
        has_failures = len(failed_subjects) > 0
        core_subjects_passed = len(core_passed) >= 3  # At least 3 core subjects
        
        # Admission requirements
        bachelor_pass = aps_score >= 23 and not has_failures
        diploma_pass = aps_score >= 19 and not has_failures
        certificate_pass = aps_score >= 17 and core_subjects_passed
        
        # Overall result
        if has_failures:
            result = "F"
        else:
            result = "P"
        
        return result, bachelor_pass, diploma_pass, certificate_pass
    
    @classmethod
    def calculate_learner_result(cls, learner_id: int, surname: str, grade: str, 
                                 subject_data: List[Tuple[str, str, int, bool, bool]]) -> LearnerResult:
        """
        Calculate complete learner result
        
        Args:
            learner_id: Learner ID
            surname: Learner surname
            grade: Learner grade
            subject_data: List of (subject_code, subject_name, mark_value, exclude_from_aps, is_core)
        """
        # Create SubjectMark objects
        subject_marks = []
        for code, name, mark_value, exclude_aps, is_core in subject_data:
            if mark_value is not None and mark_value > 0:
                level = cls.calculate_level(mark_value)
                points = cls.calculate_points(mark_value)
            else:
                level = Level.LEVEL_1
                points = 0
            
            subject_mark = SubjectMark(
                subject_code=code,
                subject_name=name,
                mark_value=mark_value,
                level=level,
                points=points,
                exclude_from_aps=exclude_aps,
                is_core=is_core
            )
            subject_marks.append(subject_mark)
        
        # Calculate totals and averages
        total, average = cls.calculate_total_and_average(subject_marks)
        
        # Calculate APS
        aps_score = cls.calculate_aps(subject_marks)
        
        # Calculate symbol
        symbol = cls.calculate_symbol(average)
        
        # Determine pass status
        result, bachelor_pass, diploma_pass, certificate_pass = cls.determine_pass_status(
            aps_score, subject_marks
        )
        
        return LearnerResult(
            learner_id=learner_id,
            surname=surname,
            grade=grade,
            subject_marks=subject_marks,
            total_marks=total,
            average_percentage=average,
            aps_score=aps_score,
            symbol=symbol,
            result=result,
            bachelor_pass=bachelor_pass,
            diploma_pass=diploma_pass,
            certificate_pass=certificate_pass
        )
    
    @classmethod
    def validate_mark(cls, mark: int) -> bool:
        """Validate mark is within acceptable range"""
        return 0 <= mark <= 100
    
    @classmethod
    def get_level_description(cls, level: Level) -> str:
        """Get human-readable level description"""
        descriptions = {
            Level.LEVEL_7: "Outstanding (80-100%)",
            Level.LEVEL_6: "Meritorious (70-79%)",
            Level.LEVEL_5: "Substantial (60-69%)",
            Level.LEVEL_4: "Moderate (50-59%)",
            Level.LEVEL_3: "Adequate (40-49%)",
            Level.LEVEL_2: "Elementary (30-39%)",
            Level.LEVEL_1: "Not achieved (0-29%)",
        }
        return descriptions.get(level, "Unknown")


# Example usage and testing
if __name__ == "__main__":
    # Test calculation with sample data
    subject_data = [
        ("ENG HL", "English Home Language", 78, False, True),
        ("MATH", "Mathematics", 85, False, True),
        ("MLIT", "Mathematical Literacy", 72, False, False),
        ("AGRS", "Agricultural Sciences", 65, False, False),
        ("LO", "Life Orientation", 80, True, True),  # Excluded from APS
        ("PHSI", "Physical Sciences", 58, False, False),
        ("LIFE", "Life Sciences", 82, False, False),
        ("GEO", "Geography", 70, False, False),
    ]
    
    result = CAPSCalculator.calculate_learner_result(
        learner_id=1,
        surname="Smith",
        grade="12A",
        subject_data=subject_data
    )
    
    print(f"Learner: {result.surname}")
    print(f"Average: {result.average_percentage:.1f}%")
    print(f"APS Score: {result.aps_score}")
    print(f"Symbol: {result.symbol.value}")
    print(f"Result: {result.result}")
    print(f"Bachelor Pass: {result.bachelor_pass}")
    print(f"Diploma Pass: {result.diploma_pass}")
    print(f"Certificate Pass: {result.certificate_pass}")
