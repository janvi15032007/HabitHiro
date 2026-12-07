from app import db
from app.models.garden import GardenPlant
from app.models.habit import Habit, HabitLog
from app.models.system import Notification
from datetime import datetime, date, timedelta


SPECIES_CATALOG = {
    'Health & Fitness': {
        'name': 'Bamboo Spire',
        'theme_color': '#ef4444',
        'icon': 'fa-dumbbell',
        'desc': 'Strong and resilient, bending in storms but never breaking.'
    },
    'Learning': {
        'name': 'Bonsai Wisdom Tree',
        'theme_color': '#3b82f6',
        'icon': 'fa-book-open',
        'desc': 'Grown through daily patience, contemplation, and study.'
    },
    'Productivity': {
        'name': 'Golden Sunflower',
        'theme_color': '#6366f1',
        'icon': 'fa-sun',
        'desc': 'Radiating focus and energy, always reaching toward light.'
    },
    'Mindfulness': {
        'name': 'Lotus Blossom',
        'theme_color': '#a855f7',
        'icon': 'fa-spa',
        'desc': 'Flourishing in quiet calm, bringing balance and serenity.'
    },
    'Nutrition': {
        'name': 'Aloe Vera Succulent',
        'theme_color': '#22c55e',
        'icon': 'fa-apple-whole',
        'desc': 'Nourishing, revitalizing, and sustained by healthy choices.'
    },
    'Sleep': {
        'name': 'Moonlight Fern',
        'theme_color': '#0ea5e9',
        'icon': 'fa-moon',
        'desc': 'Uncurling peacefully under starry skies and restful nights.'
    },
    'Social': {
        'name': 'Blooming Rose',
        'theme_color': '#f59e0b',
        'icon': 'fa-people-group',
        'desc': 'Warm, connecting, and spreading fragrance to loved ones.'
    },
    'Finance': {
        'name': 'Jade Money Tree',
        'theme_color': '#10b981',
        'icon': 'fa-piggy-bank',
        'desc': 'Cultivated through mindful discipline, prosperity, and patience.'
    },
    'Creative': {
        'name': 'Rainbow Orchid',
        'theme_color': '#ec4899',
        'icon': 'fa-palette',
        'desc': 'Vibrant and expressive, blossoming with original imagination.'
    },
    'Other': {
        'name': 'Emerald Fern',
        'theme_color': '#14b8a6',
        'icon': 'fa-seedling',
        'desc': 'Classic, steady, and thriving through small daily steps.'
    }
}


def get_species_for_habit(habit):
    """Determine plant species and metadata based on habit category or title."""
    cat_name = habit.category.name if habit.category else 'Other'
    if cat_name in SPECIES_CATALOG:
        return SPECIES_CATALOG[cat_name]
    return SPECIES_CATALOG['Other']


def sync_user_garden(user):
    """
    Ensure all active habits have a corresponding GardenPlant,
    and synchronize growth stage with persistent HabitLog completions.
    Prevents duplicate growth rewards by deriving progress from actual records.
    """
    active_habits = Habit.query.filter_by(user_id=user.id, is_active=True).all()
    plants = []
    has_changes = False

    for habit in active_habits:
        plant = GardenPlant.query.filter_by(user_id=user.id, habit_id=habit.id).first()
        spec_info = get_species_for_habit(habit)

        if not plant:
            plant = GardenPlant(
                user_id=user.id,
                habit_id=habit.id,
                species=spec_info['name'],
                stage=1,
                growth_points=0,
                water_count=0
            )
            db.session.add(plant)
            has_changes = True

        # Sync persistent growth from database completions
        completions_count = HabitLog.query.filter_by(
            user_id=user.id,
            habit_id=habit.id
        ).count()

        if plant.growth_points != completions_count:
            plant.growth_points = completions_count
            has_changes = True

        new_stage = plant.calculate_stage(completions_count)
        if plant.stage != new_stage:
            plant.stage = new_stage
            has_changes = True

        # Health status check based on latest log
        latest_log = HabitLog.query.filter_by(
            user_id=user.id,
            habit_id=habit.id
        ).order_by(HabitLog.completed_at.desc()).first()

        if latest_log:
            plant.last_watered_at = datetime.combine(latest_log.completed_at, datetime.min.time())
            days_ago = (date.today() - latest_log.completed_at).days
            if days_ago <= 1:
                plant.health_status = 'thriving'
            elif days_ago <= 3:
                plant.health_status = 'healthy'
            else:
                plant.health_status = 'thirsty'
        else:
            plant.health_status = 'thirsty'

        plants.append(plant)

    if has_changes:
        db.session.commit()

    return plants


def advance_plant_growth(user, habit):
    """
    Called upon successful habit completion.
    Safely advances the plant's growth without duplicates.
    Returns (stage_changed: bool, old_stage_name: str, new_stage_name: str, plant: GardenPlant).
    """
    plant = GardenPlant.query.filter_by(user_id=user.id, habit_id=habit.id).first()
    if not plant:
        spec_info = get_species_for_habit(habit)
        plant = GardenPlant(
            user_id=user.id,
            habit_id=habit.id,
            species=spec_info['name'],
            stage=1,
            growth_points=0,
            water_count=0
        )
        db.session.add(plant)
        db.session.flush()

    old_stage = plant.stage
    old_stage_name = plant.stage_name

    # Increment water and update timestamp
    plant.water_count = (plant.water_count or 0) + 1
    plant.last_watered_at = datetime.utcnow()
    plant.health_status = 'thriving'

    # Recalculate growth points from verified logs
    plant.sync_growth()

    stage_changed = plant.stage > old_stage
    new_stage_name = plant.stage_name

    if stage_changed:
        notif = Notification(
            user_id=user.id,
            message=f"🌱 Plant Milestone! Your '{habit.title}' plant grew into a {new_stage_name}!",
            icon='fa-seedling'
        )
        db.session.add(notif)

    db.session.commit()
    return stage_changed, old_stage_name, new_stage_name, plant


def get_garden_stats(user):
    """
    Computes comprehensive garden analytics:
    - total plants
    - mature plants
    - completed habits (total watering)
    - garden tier & overall growth score
    - closest plant to next milestone
    """
    plants = sync_user_garden(user)

    total_plants = len(plants)
    total_completions = sum(p.growth_points for p in plants)
    mature_plants = sum(1 for p in plants if p.stage >= 5)

    stage_breakdown = {
        'seed': sum(1 for p in plants if p.stage == 1),
        'sprout': sum(1 for p in plants if p.stage == 2),
        'growing': sum(1 for p in plants if p.stage == 3),
        'flowering': sum(1 for p in plants if p.stage == 4),
        'mature': sum(1 for p in plants if p.stage == 5),
    }

    # Garden Sanctuary Tiers
    tiers = [
        (0, 9, 'Seedling Nursery', 'fa-seedling', '#10b981'),
        (10, 24, 'Sprout Haven', 'fa-leaf', '#22c55e'),
        (25, 49, 'Blooming Sanctuary', 'fa-spa', '#a855f7'),
        (50, 99, 'Botanical Paradise', 'fa-tree', '#0ea5e9'),
        (100, 999999, 'Eden Oasis', 'fa-crown', '#f59e0b')
    ]

    current_tier_name = 'Seedling Nursery'
    current_tier_icon = 'fa-seedling'
    current_tier_color = '#10b981'
    next_tier_target = 10
    tier_progress = 0

    for min_c, max_c, name, icon, color in tiers:
        if min_c <= total_completions <= max_c:
            current_tier_name = name
            current_tier_icon = icon
            current_tier_color = color
            next_tier_target = max_c + 1 if max_c < 999999 else total_completions
            tier_span = max_c - min_c + 1
            completed_in_tier = total_completions - min_c
            tier_progress = min(100, int((completed_in_tier / tier_span) * 100)) if tier_span > 0 else 100
            break

    # Find closest plant to next growth milestone
    next_milestone_plant = None
    min_needed = 999
    for p in plants:
        if p.stage < 5 and p.completions_to_next_stage < min_needed:
            min_needed = p.completions_to_next_stage
            next_milestone_plant = p

    return {
        'total_plants': total_plants,
        'mature_plants': mature_plants,
        'total_completions': total_completions,
        'stage_breakdown': stage_breakdown,
        'tier_name': current_tier_name,
        'tier_icon': current_tier_icon,
        'tier_color': current_tier_color,
        'next_tier_target': next_tier_target,
        'tier_progress': tier_progress,
        'next_milestone_plant': next_milestone_plant,
        'completions_needed_for_plant': min_needed if next_milestone_plant else 0,
        'plants': plants
    }
